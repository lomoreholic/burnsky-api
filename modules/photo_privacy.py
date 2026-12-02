"""Aggregate photo-case metadata without publishing submitted records."""

import math


def public_photo_case_summary(cases):
    """Keep the legacy count names; never include case IDs or user content."""
    high_rated_count = 0
    for case in cases.values():
        try:
            rating = float(case.get('visual_rating'))
        except (TypeError, ValueError):
            continue
        if math.isfinite(rating) and 7 <= rating <= 10:
            high_rated_count += 1
    return {
        'total_cases': len(cases),
        'successful_cases': high_rated_count,
        'rating_threshold': 7,
        'verification_status': 'unverified',
    }
