"""PostGIS-aware geospatial distance + live OSRM road-network routing service.

- Uses PostgreSQL PostGIS (`ST_DistanceSphere`) automatically when installed.
- Uses public OSRM driving routes (`router.project-osrm.org`) with a 2.5s cap
  and in-memory cache for real road distance & ETA (zero API key required).
- Falls back cleanly and honestly to Haversine math when offline or on SQLite.
"""

from __future__ import annotations

import json
import math
import time
import urllib.request
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

_POSTGIS_ENABLED = False
_ROUTE_CACHE: dict[tuple[float, float, float, float], tuple[float, dict[str, Any]]] = {}
_ROUTE_CACHE_TTL_SECONDS = 1800.0  # 30 minutes cache keeps repeated polls instant


def init_postgis(engine: Engine) -> bool:
    """Attempt to enable PostGIS on PostgreSQL and detect active availability."""
    global _POSTGIS_ENABLED
    if engine.dialect.name != "postgresql":
        _POSTGIS_ENABLED = False
        return False
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
            row = conn.execute(
                text("SELECT extversion FROM pg_extension WHERE extname = 'postgis'")
            ).first()
            _POSTGIS_ENABLED = row is not None
    except Exception:
        _POSTGIS_ENABLED = False
    return _POSTGIS_ENABLED


def is_postgis_enabled() -> bool:
    return _POSTGIS_ENABLED


def get_geo_backend_name() -> str:
    return "postgis" if _POSTGIS_ENABLED else "haversine_fallback"


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_distance_km(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
    db: Session | None = None,
) -> float:
    """Compute distance via PostGIS ST_DistanceSphere when active, else Haversine."""
    if _POSTGIS_ENABLED and db is not None:
        try:
            meters = db.execute(
                text(
                    "SELECT ST_DistanceSphere("
                    "ST_SetSRID(ST_MakePoint(:lng1, :lat1), 4326), "
                    "ST_SetSRID(ST_MakePoint(:lng2, :lat2), 4326))"
                ),
                {"lat1": lat1, "lng1": lng1, "lat2": lat2, "lng2": lng2},
            ).scalar()
            if meters is not None:
                return float(meters) / 1000.0
        except Exception:
            pass
    return haversine_km(lat1, lng1, lat2, lng2)


def get_road_route_eta(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
    *,
    allow_network: bool = True,
) -> dict[str, Any]:
    """Query live OSRM road route (cached 5 min) with honest Haversine fallback."""
    key = (round(lat1, 3), round(lng1, 3), round(lat2, 3), round(lng2, 3))
    now = time.time()
    cached = _ROUTE_CACHE.get(key)
    if cached and (now - cached[0]) < _ROUTE_CACHE_TTL_SECONDS:
        return cached[1]

    if allow_network:
        url = (
            f"https://router.project-osrm.org/route/v1/driving/"
            f"{lng1:.5f},{lat1:.5f};{lng2:.5f},{lat2:.5f}?overview=false"
        )
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "GoldenHourAI/2.0"})
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            routes = data.get("routes") or []
            if routes:
                dist_km = round(float(routes[0]["distance"]) / 1000.0, 2)
                eta_min = max(2, round(float(routes[0]["duration"]) / 60.0))
                result = {
                    "distance_km": dist_km,
                    "eta_minutes": eta_min,
                    "routing_source": "osrm_live",
                }
                _ROUTE_CACHE[key] = (now, result)
                return result
        except Exception:
            pass

    dist_km = round(haversine_km(lat1, lng1, lat2, lng2), 2)
    eta_min = max(4, round((dist_km / 28.0) * 60))
    fallback = {
        "distance_km": dist_km,
        "eta_minutes": eta_min,
        "routing_source": "haversine_estimate",
    }
    _ROUTE_CACHE[key] = (now, fallback)
    return fallback
