import os

import cv2
import numpy as np

import config

WIDTH = config.WIDTH
HEIGHT = config.HEIGHT
BLOCK_SIZE = config.BLOCK_SIZE
STEP = config.STEP
PRIME = config.PRIME
COLOR_DICT = config.COLOR_DICT

BITS_PER_BLOCK = len(list(COLOR_DICT.keys())[0])
HEADER_SIZE = 8 + 128 + 8 + 4  # בבתים, אותו דבר כמו ב-encode

# רשימת הצבעים והמספר של כל צבע
color_list = np.array(list(COLOR_DICT.values()), dtype=np.int32)
symbol_list = np.array([int(k, 2) for k in COLOR_DICT.keys()], dtype=np.uint8)

ones_in_byte = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)


def frame_to_symbols(frame, rows, cols):
    # לוקחים את הפיקסל באמצע כל בלוק
    middle = BLOCK_SIZE // 2
    pixels = frame[middle:rows * STEP:STEP, middle:cols * STEP:STEP].astype(np.int32)

    # מחפשים לכל פיקסל את הצבע הכי קרוב מהרשימה
    # (הוידאו דחוס אז הצבעים לא יוצאים בדיוק אותו דבר)
    diff = pixels[:, :, None, :] - color_list[None, None, :, :]
    distance = (diff ** 2).sum(axis=3)
    closest = distance.argmin(axis=2)

    return symbol_list[closest].flatten()


def read_video_bytes(video_file, rows, cols):
    cap = cv2.VideoCapture(video_file)
    if not cap.isOpened():
        print("Error: can't open video", video_file)
        return

    leftover = np.array([], dtype=np.uint8)
    first_frame = True
    shifts = np.arange(BITS_PER_BLOCK - 1, -1, -1)  # בשביל להפריד כל סמל לביטים

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        if first_frame:
            h, w = frame.shape[:2]
            if w != WIDTH or h != HEIGHT:
                cap.release()
                raise ValueError(f"Video is {w}x{h} but should be {WIDTH}x{HEIGHT}. "
                                 "Download the full resolution version.")
            first_frame = False

        symbols = frame_to_symbols(frame, rows, cols)

        # כל סמל -> 3 ביטים
        bits = (symbols[:, None] >> shifts) & 1
        bits = bits.flatten().astype(np.uint8)
        bits = np.concatenate([leftover, bits])

        n = len(bits) - len(bits) % 8
        leftover = bits[n:]
        yield np.packbits(bits[:n]).tobytes()

    cap.release()


def bytes_to_text(data):
    data = data.rstrip(b"\x00")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        # סרטונים ישנים שמרו את השם ב-latin-1
        return data.decode("latin-1")


def decode_video(video_file, output_dir="."):
    cols = WIDTH // STEP
    rows = HEIGHT // STEP
    reader = read_video_bytes(video_file, rows, cols)

    data = bytearray()

    # קודם קוראים את ה-header
    while len(data) < HEADER_SIZE:
        chunk = next(reader, None)
        if chunk is None:
            print("Error: couldn't read the header")
            return
        data += chunk

    header = data[:HEADER_SIZE]
    data = data[HEADER_SIZE:]

    data_size = int.from_bytes(header[0:8], "big")
    if data_size == 0:
        print("Error: data size is 0")
        return

    file_name = os.path.basename(bytes_to_text(header[8:136]))
    if file_name == "":
        file_name = "recovered_file"
    file_ext = bytes_to_text(header[136:144])
    if file_ext != "" and not file_ext.startswith("."):
        file_ext = "." + file_ext
    expected_checksum = int.from_bytes(header[144:148], "big")

    output_path = os.path.join(output_dir, file_name + file_ext)
    total_bytes = (data_size + 7) // 8
    written = 0
    count = 0

    print(f"Extracting {data_size} bits to {output_path}...")
    bar_length = 40

    f = open(output_path, "wb")
    while written < total_bytes:
        if len(data) == 0:
            chunk = next(reader, None)
            if chunk is None:
                break  # הוידאו נגמר לפני הזמן
            data += chunk

        need = total_bytes - written
        part = bytes(data[:need])
        data = data[need:]

        f.write(part)
        count += int(ones_in_byte[np.frombuffer(part, dtype=np.uint8)].sum())
        written += len(part)

        filled = int(bar_length * written / total_bytes)
        bar = "█" * filled + "-" * (bar_length - filled)
        print(f"\rDecoding: |{bar}| {written / total_bytes * 100:.1f}%", end="", flush=True)
    f.close()
    reader.close()
    print()

    if written < total_bytes:
        print(f"Warning: video ended too early, only got {written} of {total_bytes} bytes")
    elif count % PRIME != expected_checksum:
        print("Warning: checksum doesn't match, the file might be corrupted")
    else:
        print("Checksum OK")
