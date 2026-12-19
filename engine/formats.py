"""Output formats. Set "format" in short.json; "resolution" still wins if given.

  shorts      1080 x 1920  vertical (YouTube Shorts, TikTok, Reels, X)   default
  youtube     1920 x 1080  horizontal
  square      1080 x 1080  (X / Instagram feed)
  shorts-4k   2160 x 3840
  youtube-4k  3840 x 2160
"""
FORMATS = {
    "shorts": (1080, 1920),
    "youtube": (1920, 1080),
    "square": (1080, 1080),
    "shorts-4k": (2160, 3840),
    "youtube-4k": (3840, 2160),
}


def resolution(short):
    if "resolution" in short:
        return tuple(short["resolution"])
    return FORMATS[short.get("format", "shorts")]
