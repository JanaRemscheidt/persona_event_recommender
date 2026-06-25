"""Feature flattening and weighted cosine similarity for persona-event matching."""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any, Iterable


FEATURE_GROUPS: dict[str, list[str]] = {
    "audience": [
        "families",
        "teenagers",
        "young_adults",
        "seniors",
        "students",
        "tourists",
        "couples",
        "singles",
        "friends",
        "locals",
        "adults",
    ],
    "style": [
        "classic",
        "contemporary",
        "alternative",
        "mainstream",
        "minimalist",
        "luxurious",
    ],
    "emotion": [
        "joyful",
        "humorous",
        "romantic",
        "dramatic",
        "melancholic",
        "exciting",
        "relaxing",
    ],
    "environment": [
        "urban",
        "nature",
        "indoor",
        "outdoor",
        "historic",
        "industrial",
    ],
    "vibes": [
        "instagrammable",
        "spiritual",
        "retro",
        "futuristic",
        "edgy",
        "bohemian",
        "surreal",
        "elegant",
        "mystical",
        "playful",
        "dark",
        "raw",
        "cozy",
    ],
}

SCALAR_GROUPS: list[str] = ["activity", "social_distance", "participation"]

GROUP_ORDER: list[str] = list(FEATURE_GROUPS.keys()) + SCALAR_GROUPS

DEFAULT_GROUP_WEIGHTS: dict[str, float] = {
    "audience": 1.0,
    "style": 1.0,
    "emotion": 1.0,
    "environment": 1.0,
    "vibes": 1.0,
    "activity": 1.0,
    "social_distance": 1.0,
    "participation": 1.0,
}


def _normalize_token(value: Any) -> str:
    if value is None:
        return ""
    text = unicodedata.normalize("NFKD", str(value))
    text = text.encode("ascii", "ignore").decode("ascii")
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return re.sub(r"_+", "_", text).strip("_")


def _empty_feature_profile() -> dict[str, dict[str, float] | float]:
    profile: dict[str, dict[str, float] | float] = {group: {key: 0.0 for key in keys} for group, keys in FEATURE_GROUPS.items()}
    profile.update({scalar: 0.0 for scalar in SCALAR_GROUPS})
    return profile


def _set_group_value(profile: dict[str, dict[str, float] | float], group: str, value: Any) -> None:
    if group in FEATURE_GROUPS:
        group_values = profile[group]
        assert isinstance(group_values, dict)

        if isinstance(value, dict):
            for feature_name, feature_score in value.items():
                normalized_name = _normalize_token(feature_name)
                if normalized_name in group_values:
                    group_values[normalized_name] = max(group_values[normalized_name], float(feature_score))
            return

        if isinstance(value, (list, tuple, set)):
            for item in value:
                normalized_item = _normalize_token(item)
                if normalized_item in group_values:
                    group_values[normalized_item] = 1.0
            return

        normalized_value = _normalize_token(value)
        if normalized_value in group_values:
            group_values[normalized_value] = 1.0
        return

    if group in SCALAR_GROUPS:
        if isinstance(value, (int, float)):
            profile[group] = float(value)
            return
        return


def _persona_feature_preferences_to_profile(persona: dict[str, Any]) -> dict[str, dict[str, float] | float]:
    profile = _empty_feature_profile()
    feature_preferences = persona.get("feature_preferences") if isinstance(persona, dict) else None

    if not isinstance(feature_preferences, dict):
        return profile

    for group_name, value in feature_preferences.items():
        if group_name == "energy":
            _set_group_value(profile, "activity", value)
            continue
        if group_name == "group":
            _set_group_value(profile, "audience", value)
            _set_group_value(profile, "participation", value)
            continue
        if group_name == "social":
            _set_group_value(profile, "social_distance", value)
            continue
        if group_name in profile:
            _set_group_value(profile, group_name, value)

    return profile


def _event_profile_from_source(event: dict[str, Any]) -> dict[str, dict[str, float] | float]:
    if not isinstance(event, dict):
        return _empty_feature_profile()

    ai_features = event.get("ai_features")
    if isinstance(ai_features, dict):
        dimensions = ai_features.get("dimensions")
        if isinstance(dimensions, dict):
            source = dimensions
        else:
            source = ai_features
    else:
        dimensions = event.get("dimensions")
        source = dimensions if isinstance(dimensions, dict) else event

    profile = _empty_feature_profile()
    if not isinstance(source, dict):
        return profile

    for group_name in FEATURE_GROUPS:
        group_value = source.get(group_name)
        if group_value is not None:
            _set_group_value(profile, group_name, group_value)

    for scalar_name in SCALAR_GROUPS:
        scalar_value = source.get(scalar_name)
        if scalar_value is not None:
            _set_group_value(profile, scalar_name, scalar_value)

    return profile


def _coerce_feature_profile(source: dict[str, Any]) -> dict[str, dict[str, float] | float]:
    if not isinstance(source, dict):
        return _empty_feature_profile()

    if source.get("feature_preferences"):
        return _persona_feature_preferences_to_profile(source)

    if source.get("ai_features") or source.get("dimensions"):
        return _event_profile_from_source(source)

    if any(group in source for group in FEATURE_GROUPS) or any(scalar in source for scalar in SCALAR_GROUPS):
        profile = _empty_feature_profile()
        for group_name in FEATURE_GROUPS:
            if group_name in source:
                _set_group_value(profile, group_name, source[group_name])
        for scalar_name in SCALAR_GROUPS:
            if scalar_name in source:
                _set_group_value(profile, scalar_name, source[scalar_name])
        return profile

    return _empty_feature_profile()


def flatten_features(source: dict[str, Any]) -> dict[str, list[float] | list[str]]:
    """Flatten a persona/event feature profile into a deterministic vector."""
    profile = _coerce_feature_profile(source)
    vector: list[float] = []
    feature_names: list[str] = []
    groups: list[str] = []

    for group_name, features_in_group in FEATURE_GROUPS.items():
        group_values = profile[group_name]
        assert isinstance(group_values, dict)
        for feature_name in features_in_group:
            vector.append(float(group_values.get(feature_name, 0.0)))
            feature_names.append(f"{group_name}_{feature_name}")
            groups.append(group_name)

    for scalar_name in SCALAR_GROUPS:
        vector.append(float(profile[scalar_name]))
        feature_names.append(scalar_name)
        groups.append(scalar_name)

    return {
        "vector": vector,
        "feature_names": feature_names,
        "groups": groups,
    }


def apply_group_weights(
    flattened_features: dict[str, list[float] | list[str]],
    group_weights: dict[str, float] | None,
) -> dict[str, list[float] | list[str]]:
    """Apply group weights evenly across all dimensions in the group."""
    weights = group_weights or DEFAULT_GROUP_WEIGHTS
    vector = flattened_features.get("vector", [])
    groups = flattened_features.get("groups", [])
    feature_names = flattened_features.get("feature_names", [])

    weighted_vector: list[float] = []
    weighted_feature_weights: list[float] = []
    for index, (value, group_name) in enumerate(zip(vector, groups)):
        if group_name in FEATURE_GROUPS:
            group_size = len(FEATURE_GROUPS[group_name])
            weight = float(weights.get(group_name, 1.0)) / max(group_size, 1)
        else:
            weight = float(weights.get(group_name, 1.0))
        weighted_vector.append(float(value) * weight)
        weighted_feature_weights.append(weight)

    return {
        "vector": weighted_vector,
        "feature_names": list(feature_names),
        "groups": list(groups),
        "feature_weights": weighted_feature_weights,
    }


def _cosine_similarity(vector_a: Iterable[float], vector_b: Iterable[float]) -> float:
    dot_product = 0.0
    norm_a = 0.0
    norm_b = 0.0

    for value_a, value_b in zip(vector_a, vector_b):
        dot_product += value_a * value_b
        norm_a += value_a * value_a
        norm_b += value_b * value_b

    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0

    return dot_product / (math.sqrt(norm_a) * math.sqrt(norm_b))


def _top_contributions(
    persona_vector: list[float],
    event_vector: list[float],
    feature_names: list[str],
    limit: int = 5,
) -> list[dict[str, float | str]]:
    contributions = []
    for index, (persona_value, event_value) in enumerate(zip(persona_vector, event_vector)):
        contribution = persona_value * event_value
        if contribution == 0.0:
            continue
        contributions.append(
            {
                "feature": feature_names[index],
                "persona_value": persona_value,
                "event_value": event_value,
                "contribution": contribution,
            }
        )

    contributions.sort(key=lambda item: abs(float(item["contribution"])), reverse=True)
    return contributions[:limit]


def _strongest_shared_feature_group(
    persona_vector: list[float],
    event_vector: list[float],
    groups: list[str],
) -> str | None:
    group_strengths: dict[str, float] = {group: 0.0 for group in FEATURE_GROUPS}

    for persona_value, event_value, group_name in zip(persona_vector, event_vector, groups):
        if group_name not in FEATURE_GROUPS:
            continue
        group_strengths[group_name] += max(0.0, float(persona_value) * float(event_value))

    strongest_group: str | None = None
    strongest_value = 0.0
    for group_name in FEATURE_GROUPS:
        value = group_strengths[group_name]
        if value > strongest_value:
            strongest_value = value
            strongest_group = group_name

    return strongest_group


def _top_shared_features(
    persona_vector: list[float],
    event_vector: list[float],
    feature_names: list[str],
    groups: list[str],
    limit: int = 3,
) -> list[dict[str, float | str]]:
    shared_features: list[dict[str, float | str]] = []

    for persona_value, event_value, feature_name, group_name in zip(
        persona_vector,
        event_vector,
        feature_names,
        groups,
    ):
        if group_name not in FEATURE_GROUPS:
            continue

        shared_strength = max(0.0, float(persona_value) * float(event_value))
        if shared_strength == 0.0:
            continue

        if feature_name.startswith(f"{group_name}_"):
            feature_key = feature_name[len(group_name) + 1 :]
        else:
            feature_key = feature_name

        shared_features.append(
            {
                "group": group_name,
                "feature": feature_key,
                "strength": shared_strength,
            }
        )

    shared_features.sort(key=lambda item: float(item["strength"]), reverse=True)
    return shared_features[:limit]


def _normalize_series_token(value: Any) -> str:
    if value is None:
        return ""
    text = unicodedata.normalize("NFKD", str(value))
    text = text.encode("ascii", "ignore").decode("ascii")
    text = text.lower().strip()
    return re.sub(r"\s+", " ", text)


def _event_series_key(event: dict[str, Any]) -> str:
    if not isinstance(event, dict):
        return ""

    location = event.get("location", {})
    venue_name = ""
    venue_address = ""
    if isinstance(location, dict):
        venue_name = location.get("name", "") or ""
        address = location.get("address", {})
        if isinstance(address, dict):
            venue_address = address.get("streetAddress", "") or ""

    performer = event.get("performer")
    performer_name = ""
    if isinstance(performer, list) and performer:
        first_performer = performer[0]
        if isinstance(first_performer, dict):
            performer_name = first_performer.get("name", "") or ""
        else:
            performer_name = str(first_performer)
    elif isinstance(performer, dict):
        performer_name = performer.get("name", "") or ""
    elif performer:
        performer_name = str(performer)

    keywords = event.get("keywords", [])
    if isinstance(keywords, list):
        keyword_text = ",".join(_normalize_series_token(keyword) for keyword in keywords)
    else:
        keyword_text = _normalize_series_token(keywords)

    name_norm = _normalize_series_token(event.get("name", "") or "")
    if not name_norm:
        # Prefer stable id/url if name missing
        stable_id = event.get("@id") or event.get("url") or event.get("startDate") or event.get("date") or ""
        if stable_id:
            return f"id:{_normalize_series_token(stable_id)}"
        return f"fallback:{_normalize_series_token(venue_name)}|{_normalize_series_token(event.get('startDate') or event.get('date') or '')}"

    fingerprint = "|".join(
        [
            name_norm,
            _normalize_series_token(event.get("@type", "")),
            _normalize_series_token(venue_name),
            _normalize_series_token(venue_address),
            _normalize_series_token(performer_name),
            keyword_text,
            _normalize_series_token((event.get("description", "") or "")[:200]),
        ]
    )
    return f"fingerprint:{fingerprint}"


def compute_weighted_cosine_similarity(
    persona: dict[str, Any],
    event: dict[str, Any],
    group_weights: dict[str, float] | None,
    debug: bool = False,
) -> dict[str, Any]:
    """Compute weighted cosine similarity between a persona and an event."""
    persona_flattened = flatten_features(persona)
    event_flattened = flatten_features(event)

    persona_weighted = apply_group_weights(persona_flattened, group_weights)
    event_weighted = apply_group_weights(event_flattened, group_weights)

    persona_vector = persona_weighted["vector"]
    event_vector = event_weighted["vector"]
    score = _cosine_similarity(persona_vector, event_vector)

    result: dict[str, Any] = {
        "score": score,
        "vector_length": len(persona_vector),
        "strongest_feature_group": _strongest_shared_feature_group(
            list(persona_vector),
            list(event_vector),
            list(persona_weighted["groups"]),
        ),
        "top_shared_features": _top_shared_features(
            list(persona_vector),
            list(event_vector),
            list(persona_weighted["feature_names"]),
            list(persona_weighted["groups"]),
        ),
    }

    if debug:
        result["debug"] = {
            "feature_names": persona_weighted["feature_names"],
            "persona_vector": persona_vector,
            "event_vector": event_vector,
            "top_contributions": _top_contributions(
                list(persona_vector),
                list(event_vector),
                list(persona_weighted["feature_names"]),
            ),
        }

    return result


def rank_events_for_persona(
    persona: dict[str, Any],
    events: list[dict[str, Any]],
    group_weights: dict[str, float] | None = None,
    limit: int | None = None,
    debug: bool = False,
) -> list[dict[str, Any]]:
    """Rank events for a persona in descending cosine similarity order."""
    ranked_events: list[dict[str, Any]] = []
    seen_series: set[str] = set()

    for event in events:
        series_key = _event_series_key(event)
        if series_key in seen_series:
            continue
        seen_series.add(series_key)

        similarity = compute_weighted_cosine_similarity(persona, event, group_weights, debug=debug)
        ranked_item = {
            "score": similarity["score"],
            "vector_length": similarity["vector_length"],
            "strongest_feature_group": similarity.get("strongest_feature_group"),
            "top_shared_features": similarity.get("top_shared_features", []),
            "event": event,
        }
        if debug and "debug" in similarity:
            ranked_item["debug"] = similarity["debug"]
        ranked_events.append(ranked_item)

    ranked_events.sort(key=lambda item: float(item["score"]), reverse=True)

    if limit is not None and limit >= 0:
        return ranked_events[:limit]

    return ranked_events
