"""Approximate NOAA-style solar position for a specified aware timestamp.

Clear-sky art direction only. Does not reconstruct historical weather.
Unreal coordinate convention: X east, Y south, Z up.
"""
import math
from datetime import datetime
from rasterio.warp import transform


def solar_position(latitude,longitude,when):
    if when.utcoffset() is None:
        raise ValueError("Solar timestamp needs an explicit UTC offset")
    if not -90<latitude<90 or not -180<=longitude<=180:
        raise ValueError("Invalid geographic coordinates")
    hour=when.hour+when.minute/60+when.second/3600
    year_days=366 if when.year%4==0 and (when.year%100!=0 or when.year%400==0) else 365
    g=2*math.pi/year_days*(when.timetuple().tm_yday-1+(hour-12)/24)
    eq=229.18*(.000075+.001868*math.cos(g)-.032077*math.sin(g)
                 -.014615*math.cos(2*g)-.040849*math.sin(2*g))
    dec=(.006918-.399912*math.cos(g)+.070257*math.sin(g)
         -.006758*math.cos(2*g)+.000907*math.sin(2*g)
         -.002697*math.cos(3*g)+.00148*math.sin(3*g))
    solar_minutes=(hour*60+eq+4*longitude-when.utcoffset().total_seconds()/60)%1440
    ha=math.radians(solar_minutes/4-180)
    lat=math.radians(latitude)
    east=-math.cos(dec)*math.sin(ha)
    north=math.cos(lat)*math.sin(dec)-math.sin(lat)*math.cos(dec)*math.cos(ha)
    up=math.sin(lat)*math.sin(dec)+math.cos(lat)*math.cos(dec)*math.cos(ha)
    altitude=math.degrees(math.asin(max(-1,min(1,up))))
    azimuth=math.degrees(math.atan2(east,north))%360
    return {"altitude_deg":altitude,"azimuth_deg":azimuth,
            "light_pitch_deg":-altitude,"light_yaw_deg":math.degrees(math.atan2(north,-east))}


def build_lighting(geo,timestamp):
    lon,lat=transform(geo["crs_wkt"],"EPSG:4326",
        [geo["origin_easting_m"]],[geo["origin_northing_m"]])
    when=datetime.fromisoformat(timestamp)
    result=solar_position(lat[0],lon[0],when)
    if result["altitude_deg"]<8:
        raise ValueError("Daylight preset requires sun above 8 degrees")
    return {**result,"timestamp":when.isoformat(),"latitude":lat[0],"longitude":lon[0],
        "intensity_lux":90000,"source":"Approximate geometric sun position; clear-sky artistic lighting"}
