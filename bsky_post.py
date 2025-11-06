#!/usr/bin/env python3

"""
Script to create posts on Bluesky using its API, with support for text, images, movie clips, and embeds.
Supports both live extraction and pre-processed video uploads.
"""

import re
import os
import sys
import json
import argparse
import subprocess
from typing import Dict, List
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Configuration file for storing credentials
CONFIG_FILE = os.path.expanduser("~/Programming/bluesky/.bluesky_config.json")

def save_credentials(handle, password):
    """Save Bluesky credentials to a config file."""
    config = {
        "handle": handle,
        "password": password
    }
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f)
    os.chmod(CONFIG_FILE, 0o600)  # Set restrictive permissions
    print(f"Credentials saved to {CONFIG_FILE}")

def load_credentials():
    """Load Bluesky credentials from config file."""
    if not os.path.exists(CONFIG_FILE):
        return None, None
    
    try:
        with open(CONFIG_FILE, 'r') as f:
            config = json.load(f)
        return config.get('handle'), config.get('password')
    except (json.JSONDecodeError, PermissionError):
        return None, None

def bsky_login_session(pds_url: str, handle: str, password: str) -> Dict:
    resp = requests.post(
        f"{pds_url}/xrpc/com.atproto.server.createSession",
        json={"identifier": handle, "password": password},
    )
    resp.raise_for_status()
    return resp.json()

def parse_mentions(text: str) -> List[Dict]:
    spans = []
    mention_regex = rb"[$|\W](@([a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)"
    text_bytes = text.encode("UTF-8")
    for m in re.finditer(mention_regex, text_bytes):
        spans.append({
            "start": m.start(1),
            "end": m.end(1),
            "handle": m.group(1)[1:].decode("UTF-8"),
        })
    return spans

def parse_urls(text: str) -> List[Dict]:
    spans = []
    url_regex = rb"[$|\W](https?:\/\/(www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b([-a-zA-Z0-9()@:%_\+.~#?&//=]*[-a-zA-Z0-9@%_\+~#//=])?)"
    text_bytes = text.encode("UTF-8")
    for m in re.finditer(url_regex, text_bytes):
        spans.append({
            "start": m.start(1),
            "end": m.end(1),
            "url": m.group(1).decode("UTF-8"),
        })
    return spans

def upload_file(pds_url, access_token, filename, file_bytes, mimetype) -> Dict:
    resp = requests.post(
        f"{pds_url}/xrpc/com.atproto.repo.uploadBlob",
        headers={
            "Content-Type": mimetype,
            "Authorization": f"Bearer {access_token}",
        },
        data=file_bytes,
    )
    resp.raise_for_status()
    return resp.json()["blob"]

def upload_video(pds_url: str, access_token: str, filename: str, file_bytes: bytes) -> Dict:
    """Upload video using the blob endpoint with proper video mimetype and aspect ratio."""
    resp = requests.post(
        f"{pds_url}/xrpc/com.atproto.repo.uploadBlob",
        headers={
            "Content-Type": "video/mp4",
            "Authorization": f"Bearer {access_token}",
        },
        data=file_bytes,
    )
    resp.raise_for_status()
    blob = resp.json()["blob"]
    
    # Extract video metadata using ffprobe
    try:
        probe_cmd = ["ffprobe", "-v", "error", "-show_entries", 
                     "stream=width,height,duration,sample_aspect_ratio,display_aspect_ratio", "-of", "json", filename]
        result = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=10)
        probe_data = json.loads(result.stdout)
        
        video_stream = probe_data['streams'][0]
        width = video_stream.get('width')
        height = video_stream.get('height')
        duration = int(float(video_stream.get('duration', 0)))
        
        # Try to get display aspect ratio first
        dar = video_stream.get('display_aspect_ratio')
        if dar:
            dar_parts = dar.split(':')
            if len(dar_parts) == 2:
                dar_width, dar_height = int(dar_parts[0]), int(dar_parts[1])
                # Calculate actual display dimensions based on DAR
                aspect_ratio = dar_width / dar_height
                # Use the video height as baseline and calculate width from DAR
                display_width = int(height * aspect_ratio)
                display_height = height
                print(f"DEBUG - Video metadata (DAR): {display_width}x{display_height} (from DAR {dar})")
                width, height = display_width, display_height
            else:
                print(f"DEBUG - Video metadata: {width}x{height}, {duration}s")
        else:
            print(f"DEBUG - Video metadata: {width}x{height}, {duration}s")
            
    except Exception as e:
        print(f"Warning: Could not extract video metadata: {e}")
        width, height, duration = None, None, 0
    
    video_embed = {
        "$type": "app.bsky.embed.video",
        "video": blob,
    }
    
    # Add aspect ratio if we have dimensions
    if width and height:
        video_embed["aspectRatio"] = {
            "width": width,
            "height": height
        }
    
    return video_embed
    """Upload video using the blob endpoint with proper video mimetype and aspect ratio."""
    resp = requests.post(
        f"{pds_url}/xrpc/com.atproto.repo.uploadBlob",
        headers={
            "Content-Type": "video/mp4",
            "Authorization": f"Bearer {access_token}",
        },
        data=file_bytes,
    )
    resp.raise_for_status()
    blob = resp.json()["blob"]
    
    # Extract video metadata using ffprobe
    try:
        probe_cmd = ["ffprobe", "-v", "error", "-show_entries", 
                     "stream=width,height,duration", "-of", "json", filename]
        result = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=10)
        probe_data = json.loads(result.stdout)
        
        video_stream = probe_data['streams'][0]
        width = video_stream.get('width')
        height = video_stream.get('height')
        duration = int(float(video_stream.get('duration', 0)))
        
        print(f"DEBUG - Video metadata: {width}x{height}, {duration}s")
    except Exception as e:
        print(f"Warning: Could not extract video metadata: {e}")
        width, height, duration = None, None, 0
    
    video_embed = {
        "$type": "app.bsky.embed.video",
        "video": blob,
    }
    
    # Add aspect ratio if we have dimensions
    if width and height:
        video_embed["aspectRatio"] = {
            "width": width,
            "height": height
        }
    
    return video_embed

def find_largest_file(directory):
    files = [os.path.join(directory, f) for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f))]
    if not files:
        raise Exception(f"No files found in directory: {directory}")
    return max(files, key=os.path.getsize)

def calculate_duration(start, end):
    def time_to_seconds(t):
        parts = t.split(":")
        if len(parts) == 2:
            # If it's in MM:SS format, assume hours is 0
            h, m, s = 0, int(parts[0]), int(parts[1])
        elif len(parts) == 3:
            # If it's in HH:MM:SS format
            h, m, s = map(int, parts)
        else:
            raise ValueError(f"Invalid time format: {t}")
        return h * 3600 + m * 60 + s
    return str(time_to_seconds(end) - time_to_seconds(start))

def extract_clip(movie_path, time_range, output_path):
    start, end = time_range.split('-')
    duration = calculate_duration(start, end)

    # Ensure the output directory exists
    output_dir = os.path.join(SCRIPT_DIR, "video_output")
    os.makedirs(output_dir, exist_ok=True)

    # Set the full output path in the video_output directory
    output_file = os.path.join(output_dir, os.path.basename(output_path))

    command = [
        "ffmpeg", "-i", movie_path, "-ss", start, "-t", duration,
        "-c:v", "libx264", "-c:a", "aac", "-strict", "experimental", "-loglevel", "info", output_file
    ]
    
    # Use subprocess.Popen for real-time output
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    # Print ffmpeg's output line by line in real-time
    for line in process.stderr:
        # ffmpeg prints progress information to stderr
        print(line.decode("utf-8").strip())
        
    process.communicate()

    if process.returncode != 0:
        raise Exception(f"FFmpeg error: {process.stderr.decode('utf-8')}")

    return output_file


def create_post(args, clip_path):
    try:
        session = bsky_login_session(args.pds_url, args.handle, args.password)
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        post = {
            "$type": "app.bsky.feed.post",
            "text": args.text or "Posting a movie clip!",
            "createdAt": now,
        }

        # Handle pre-processed video upload
        if args.video:
            if not os.path.exists(args.video):
                raise Exception(f"Video file not found: {args.video}")
            
            print(f"Using pre-processed video: {args.video}")
            
            with open(args.video, "rb") as f:
                clip_bytes = f.read()
            
            print(f"Clip size: {len(clip_bytes)} bytes")
            
            video_blob = upload_video(
                args.pds_url, session["accessJwt"], args.video, clip_bytes
            )
            
            post["embed"] = video_blob
        
        # Handle live extraction (original behavior)
        elif args.movie and args.time:
            movie_dir = os.path.join("/mnt/nas/Media/Movies", args.movie)
            if not os.path.exists(movie_dir):
                raise Exception(f"Movie directory not found: {movie_dir}")
            
            largest_file = find_largest_file(movie_dir)
            
            print(f"Extracting clip from: {largest_file}")
            
            # Set the output directory for the clip
            output_dir = os.path.join(SCRIPT_DIR, "video_output")
            os.makedirs(output_dir, exist_ok=True)  # Ensure the directory exists
            
            # Define the full path for the output clip
            clip_output_path = os.path.join(output_dir, f"{args.movie.replace(' ', '_')}_clip.mp4")
            extract_clip(largest_file, args.time, clip_output_path)

            # Upload the movie clip as a video blob
            with open(clip_output_path, "rb") as f:
                clip_bytes = f.read()
            
            print(f"Clip size: {len(clip_bytes)} bytes")
            
            video_blob = upload_video(
                args.pds_url, session["accessJwt"], clip_output_path, clip_bytes
            )

            post["embed"] = video_blob

        print("Preparing to post:", json.dumps(post, indent=2))

        resp = requests.post(
            f"{args.pds_url}/xrpc/com.atproto.repo.createRecord",
            headers={"Authorization": f"Bearer {session['accessJwt']}"},
            json={
                "repo": session["did"],
                "collection": "app.bsky.feed.post",
                "record": post,
            },
        )
        resp.raise_for_status()
        print("Post successful!")

    except requests.exceptions.HTTPError as e:
        print(f"HTTP Error: {e}")
        print(f"Response content: {e.response.text}")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


def main():
    parser = argparse.ArgumentParser(description="bsky.app post upload example script")
    
    # If no arguments are provided, show an example
    if len(sys.argv) == 1:
        print("Example usage:")
        print("  With live extraction:")
        print("    python bsky_post.py --movie \"A Quiet Place (2018)\" --time 48:12-48:30")
        print("  With pre-processed video:")
        print("    python bsky_post.py --video video_output/Movie_Name_clip.mp4 --text \"Movie Name (Year)\"")
        sys.exit(0)

    parser.add_argument(
        "--pds-url", default=os.environ.get("ATP_PDS_HOST") or "https://bsky.social"
    )
    
    # Try to load credentials if not provided
    saved_handle, saved_password = load_credentials()
    
    parser.add_argument("--handle", 
                        default=saved_handle, 
                        required=saved_handle is None, 
                        help="Bluesky handle (e.g., username.bsky.social)")
    parser.add_argument("--password", 
                        default=saved_password, 
                        required=saved_password is None, 
                        help="Bluesky account password")
    parser.add_argument("--save-creds", action="store_true", help="Save credentials for future use")
    
    # Video source options (mutually exclusive)
    video_group = parser.add_mutually_exclusive_group(required=True)
    video_group.add_argument("--video", help="Path to pre-processed video file")
    video_group.add_argument("--movie", help="The movie directory name (for live extraction)")
    
    parser.add_argument("--time", help="The timestamp range in the format start-end (e.g., 48:12-48:30). Required with --movie")
    
    # Modify text argument to use movie name by default
    parser.add_argument("--text", help="Post text content")
    
    parser.add_argument("--image", action="append", help="Image file paths")
    parser.add_argument("--alt-text", help="Alt text for images")
    parser.add_argument("--lang", action="append", help="Language for the post")
    parser.add_argument("--reply-to", help="URI of the post to reply to")
    parser.add_argument("--embed-url", help="URL to embed")
    parser.add_argument("--embed-ref", help="Reference URI to embed")
    
    args = parser.parse_args()
    
    # Validate that --time is provided when using --movie
    if args.movie and not args.time:
        parser.error("--time is required when using --movie")

    # Save credentials if requested
    if args.save_creds:
        save_credentials(args.handle, args.password)

    # Use movie name as default text if not provided and using --movie
    if not args.text and args.movie:
        args.text = args.movie

    if args.image and len(args.image) > 4:
        print("At most 4 images per post", file=sys.stderr)
        sys.exit(-1)

    # Modify output filename to match movie directory
    clip_path = os.path.join(os.getcwd(), f"{args.movie.replace(' ', '_')}_clip.mp4") if args.movie else args.video

    # Create the post
    create_post(args, clip_path)

if __name__ == "__main__":
    main()
