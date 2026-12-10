import math
import os

import imageio
import numpy as np

import config

WIDTH = config.WIDTH
HEIGHT = config.HEIGHT
BLOCK_SIZE = config.BLOCK_SIZE
STEP = config.STEP
FPS = config.FPS
PRIME = config.PRIME
COLOR_DICT = config.COLOR_DICT

BITS_PER_BLOCK = len(list(COLOR_DICT.keys())[0])  # כמה ביטים יש בכל בלוק (לפי אורך המפתח)
READ_SIZE = 1024 * 1024  # קוראים את הקובץ ב-1MB כל פעם

# טבלה: מספר הסמל -> צבע
# הופכים את הצבע (RGB -> BGR) כי ה-decode קורא עם cv2 שעובד ב-BGR
colors = np.zeros((2 ** BITS_PER_BLOCK, 3), dtype=np.uint8)
for key in COLOR_DICT:
    r, g, b = COLOR_DICT[key]
    colors[int(key, 2)] = [b, g, r]

# כמה ביטים דולקים בכל בייט (בשביל ה-checksum)
ones_in_byte = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)

print("Loaded", len(COLOR_DICT), "colors,", BITS_PER_BLOCK, "bits per block")


def calculate_metrics(filepath):
    count = 0
    f = open(filepath, "rb")
    while True:
        data = f.read(READ_SIZE)
        if not data:
            break
        arr = np.frombuffer(data, dtype=np.uint8)
        count += int(ones_in_byte[arr].sum())
    f.close()

    size_in_bits = os.path.getsize(filepath) * 8
    return size_in_bits, count % PRIME


def create_header(total_bits, name, ext, checksum):
    # header: 8 bytes size, 128 bytes name, 8 bytes extension, 4 bytes checksum
    name_bytes = name.encode("utf-8")[:128]
    name_bytes = name_bytes + b"\x00" * (128 - len(name_bytes))

    ext = ext.replace(".", "")
    ext_bytes = ext.encode("utf-8")[:8]
    ext_bytes = ext_bytes + b"\x00" * (8 - len(ext_bytes))

    return total_bits.to_bytes(8, "big") + name_bytes + ext_bytes + checksum.to_bytes(4, "big")


def bits_to_symbols(bits):
    # כל 3 ביטים הופכים למספר אחד (0-7)
    bits = bits.reshape(-1, BITS_PER_BLOCK)
    result = np.zeros(len(bits), dtype=np.uint8)
    for i in range(BITS_PER_BLOCK):
        result = result * 2 + bits[:, i]
    return result


def read_symbols(filepath, header):
    # מחזיר סמלים חלק אחרי חלק כדי לא לטעון קובץ ענק לזיכרון
    leftover = np.array([], dtype=np.uint8)  # ביטים שנשארו ולא הספיקו לבלוק שלם

    f = open(filepath, "rb")
    first = True
    while True:
        if first:
            data = header
            first = False
        else:
            data = f.read(READ_SIZE)
            if not data:
                break

        bits = np.unpackbits(np.frombuffer(data, dtype=np.uint8))
        bits = np.concatenate([leftover, bits])

        n = len(bits) - len(bits) % BITS_PER_BLOCK
        leftover = bits[n:]
        yield bits_to_symbols(bits[:n])
    f.close()

    # אם נשארו ביטים בסוף משלימים עם אפסים
    if len(leftover) > 0:
        last = np.zeros(BITS_PER_BLOCK, dtype=np.uint8)
        last[:len(leftover)] = leftover
        yield bits_to_symbols(last)


def get_frames(filepath, header, blocks_per_frame):
    buffer = np.array([], dtype=np.uint8)
    for symbols in read_symbols(filepath, header):
        buffer = np.concatenate([buffer, symbols])
        while len(buffer) >= blocks_per_frame:
            yield buffer[:blocks_per_frame]
            buffer = buffer[blocks_per_frame:]

    # הפריים האחרון לא מלא אז משלימים עם אפסים
    if len(buffer) > 0:
        last = np.zeros(blocks_per_frame, dtype=np.uint8)
        last[:len(buffer)] = buffer
        yield last


def print_progress(done, total):
    bar_length = 40
    filled = int(bar_length * done / total)
    bar = "█" * filled + "-" * (bar_length - filled)
    print(f"\rEncoding: |{bar}| {done / total * 100:.1f}% (Frame {done}/{total})", end="", flush=True)


def encode_to_video(filepath, preset=None, crf=None):
    if preset is None:
        preset = config.X264_PRESET
    if crf is None:
        crf = config.CRF

    base_name, ext = os.path.splitext(os.path.basename(filepath))
    output_video = base_name + "_encoded.mp4"

    total_data_bits, checksum = calculate_metrics(filepath)
    header = create_header(total_data_bits, base_name, ext, checksum)

    total_bits = len(header) * 8 + total_data_bits
    total_blocks = math.ceil(total_bits / BITS_PER_BLOCK)

    cols = WIDTH // STEP
    rows = HEIGHT // STEP
    blocks_per_frame = cols * rows

    total_frames = math.ceil(total_blocks / blocks_per_frame)
    if total_frames < FPS * 3:  # לפחות 3 שניות של וידאו
        total_frames = FPS * 3

    writer = imageio.get_writer(output_video, fps=FPS, codec="libx264", macro_block_size=8,
                                ffmpeg_params=["-crf", str(crf), "-preset", preset,
                                               "-tune", "animation", "-threads", "0"])

    print(f"Encoding {total_data_bits} bits into {total_frames} frames...")

    frame = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    written = 0
    for symbols in get_frames(filepath, header, blocks_per_frame):
        block_colors = colors[symbols].reshape(rows, cols, 3)

        # מציירים כל פיקסל בתוך הבלוק לכל הבלוקים ביחד
        # (הרווחים בין הבלוקים נשארים שחורים)
        for y in range(BLOCK_SIZE):
            for x in range(BLOCK_SIZE):
                frame[y:rows * STEP:STEP, x:cols * STEP:STEP] = block_colors

        writer.append_data(frame)
        written += 1
        print_progress(written, total_frames)

    # אם הקובץ קטן מדי משלימים בפריימים שחורים
    if written < total_frames:
        frame[:] = 0
        while written < total_frames:
            writer.append_data(frame)
            written += 1
            print_progress(written, total_frames)

    writer.close()
    print("\nDone! saved to", output_video)
