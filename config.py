WIDTH, HEIGHT = 3840, 2160
BLOCK_SIZE = 8
SPACING = 8
STEP = BLOCK_SIZE + SPACING
FPS = 30
PRIME = 104729

# video settings, can change with --preset / --crf
# veryslow = small video but takes forever, veryfast = fast but bigger video
CRF = 18
X264_PRESET = "veryslow"

COLOR_DICT = {
    "000": (0, 0, 0),
    "001": (0, 0, 255),
    "010": (0, 255, 0),
    "011": (0, 255, 255),
    "100": (255, 0, 0),
    "101": (255, 0, 255),
    "110": (255, 255, 0),
    "111": (255, 255, 255)

}
""" turns out trying to use 0 64 128 255 is making the video heavier than it should be, so I will use 0 255 instead.

_basic_values = {
    "00": 0,
    "01": 64,
    "10": 128,
    "11": 255
}


COLOR_DICT = {}

for r_text, r_num in _basic_values.items():
    for g_text, g_num in _basic_values.items():
        for b_text, b_num in _basic_values.items():
            key = r_text + g_text + b_text
            COLOR_DICT[key] = (r_num, g_num, b_num)

"""
