"""Offline set plates. Registration lines are stored in native image pixels."""
from functools import lru_cache

# Match each photographed surface to the same contact plane used by the
# presenter matte, floor shadows and product projection.
PLATES = {
    'willow': ('林影窗边', 1209),
    'glacier': ('冰蓝展厅', 1070),
    'kitchen': ('暖木厨房', 1059),
    'apricot': ('杏色拱廊', 1201),
}
BACKGROUNDS = {'studio': '经典直播间', **{k: v[0] for k, v in PLATES.items()}}


def render(code, q, floor):
    import cv2 as cv
    import numpy as np
    from engine import asset
    _, edge = PLATES[code]
    raw = asset(f'set-{code}.png')
    w, h = round(720*q), round(1280*q)
    horizon = round((924 if floor else 795)*q)
    return np.vstack((cv.resize(raw[:edge], (w, horizon)),
                      cv.resize(raw[edge:], (w, h-horizon))))


@lru_cache(maxsize=6)
def thumbnail(code):
    import cv2 as cv
    from engine import asset
    from compose import room
    image = asset('pose9.jpg') if code == 'source' else room(1, False, code)
    thumb = cv.resize(image, (162, 288), interpolation=cv.INTER_AREA)
    return cv.imencode('.jpg', thumb, [cv.IMWRITE_JPEG_QUALITY, 91])[1].tobytes()
