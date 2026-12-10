import os
import argparse
import subprocess
import encode
import decode

def run_encode(args):
    if not os.path.isfile(args.filepath):
        raise FileNotFoundError(f"File '{args.filepath}' not found.")
    encode.encode_to_video(args.filepath, preset=args.preset, crf=args.crf)

def run_decode(args):
    if not os.path.isfile(args.videopath):
        raise FileNotFoundError(f"Video '{args.videopath}' not found.")
    decode.decode_video(args.videopath, output_dir=args.dir)

def run_download(args):
    command = ["yt-dlp", "-P", args.dir, "-o", "%(title)s.%(ext)s", args.url]
    try:
        subprocess.run(command, check=True)
        print("Download completed successfully.")
    except subprocess.CalledProcessError as e:
        print(f"Download failed with exit code {e.returncode}.")

def main():
    parser = argparse.ArgumentParser(description="YouTube Drive")
    subparsers = parser.add_subparsers(dest="command", required=True)

    parser_encode = subparsers.add_parser("encode", help="Encode a file to video")
    parser_encode.add_argument("filepath")
    parser_encode.add_argument("-p", "--preset", default=None,
                               help="x264 preset (veryslow = smallest file, veryfast = fastest). Default: config.X264_PRESET")
    parser_encode.add_argument("--crf", type=int, default=None, help="x264 CRF (default: config.CRF)")
    parser_encode.set_defaults(func=run_encode)

    parser_decode = subparsers.add_parser("decode", help="Decode a video back to file")
    parser_decode.add_argument("videopath")
    parser_decode.add_argument("-d", "--dir", default=os.getcwd(), help="Output directory")
    parser_decode.set_defaults(func=run_decode)

    parser_download = subparsers.add_parser("download", help="Download a video from YouTube")
    parser_download.add_argument("url")
    parser_download.add_argument("-d", "--dir", default=os.getcwd(), help="Output directory")
    parser_download.set_defaults(func=run_download)

    args = parser.parse_args()
    if args.command == "encode":
        run_encode(args)
    elif args.command == "decode":
        run_decode(args)
    elif args.command == "download":
        run_download(args)
    else:
        print("Error: Unknown command")

if __name__ == "__main__":
    main()