#!/usr/bin/env python3

import os
import sys
import subprocess
import random
from datetime import datetime

# Path to the movie timestamps file
MOVIE_LIST_PATH = os.path.expanduser("movie_timestamps.txt")
OUTPUT_DIR = os.path.join(os.getcwd(), "video_output")

def read_movie_list():
    """Read the movie list file, returning unposted entries."""
    try:
        with open(MOVIE_LIST_PATH, 'r') as f:
            lines = f.readlines()
    except FileNotFoundError:
        print(f"Error: Movie list file not found at {MOVIE_LIST_PATH}")
        sys.exit(1)
    
    # Filter out lines that are already marked as posted (start with #)
    unposted_lines = [line.strip() for line in lines if line.strip() and not line.strip().startswith('#')]
    
    # Shuffle the unposted lines
    random.shuffle(unposted_lines)
    
    return unposted_lines

def mark_as_posted(line):
    """Mark the line as posted by commenting it out."""
    try:
        with open(MOVIE_LIST_PATH, 'r') as f:
            lines = f.readlines()
        
        # Replace the line with a commented version
        updated_lines = []
        for existing_line in lines:
            if existing_line.strip() == line:
                updated_lines.append(f"# {line}\n")
            else:
                updated_lines.append(existing_line)
        
        with open(MOVIE_LIST_PATH, 'w') as f:
            f.writelines(updated_lines)
            
    except Exception as e:
        print(f"Error marking line as posted: {e}")
        sys.exit(1)

def get_movie_for_today(unposted_movies):
    """Check for a movie with today's date, else pick randomly."""
    today = datetime.now().strftime("%m/%d")
    
    for movie_line in unposted_movies:
        if today in movie_line:
            print(f"Found movie scheduled for today ({today}): {movie_line}")
            return movie_line
    
    selected = random.choice(unposted_movies) if unposted_movies else None
    if selected:
        print(f"No movie scheduled for today, randomly selected: {selected}")
    return selected

def find_existing_clip(movie_name):
    """Check if a processed clip already exists for this movie."""
    base_name = f"{movie_name.replace(' ', '_')}_clip.mp4"
    clip_path = os.path.join(OUTPUT_DIR, base_name)
    
    if os.path.exists(clip_path):
        return clip_path
    
    # Check for duplicates (_2, _3, etc.)
    counter = 2
    while True:
        name_without_ext = base_name.replace('.mp4', '')
        duplicate_name = f"{name_without_ext}_{counter}.mp4"
        clip_path = os.path.join(OUTPUT_DIR, duplicate_name)
        
        if os.path.exists(clip_path):
            return clip_path
        
        # If we've checked up to _10 and nothing exists, assume no clip exists
        if counter > 10:
            return None
        
        counter += 1

def main():
    print("=" * 60)
    print("Movie Clip Auto-Poster")
    print("=" * 60)
    
    # Read the shuffled unposted movie list
    unposted_movies = read_movie_list()
    
    if not unposted_movies:
        print("No unposted movies in the list.")
        sys.exit(0)
    
    print(f"Found {len(unposted_movies)} unposted movie(s)")
    
    # Get the movie for today if applicable
    movie_line = get_movie_for_today(unposted_movies)
    
    if not movie_line:
        print("No available movies to post.")
        sys.exit(0)
    
    try:
        # Split the line into movie name and timestamp
        parts = movie_line.split(', ')
        if len(parts) < 2:
            raise ValueError("Invalid format")
        
        movie = parts[0]
        timestamp = parts[1].split()[0]  # Remove date if present
        
        print(f"\nMovie: {movie}")
        print(f"Timestamp: {timestamp}")
        print("-" * 60)
        
        # Check if a processed clip already exists
        existing_clip = find_existing_clip(movie)
        
        if existing_clip:
            print(f"Found pre-processed clip: {existing_clip}")
            print("Using existing clip instead of re-processing...")
            
            # Construct command with --video flag
            command = [
                'python',
                os.path.expanduser('bsky_post.py'),
                '--video', existing_clip,
                '--text', movie
            ]
        else:
            print("No pre-processed clip found, will extract during upload...")
            
            # Construct the original command with --movie and --time
            command = [
                'python',
                os.path.expanduser('bsky_post.py'),
                '--movie', movie,
                '--time', timestamp
            ]
        
        print(f"Running command: {' '.join(command)}\n")
        
        # Run the command with real-time output to terminal
        result = subprocess.run(
            command,
            stdout=sys.stdout,
            stderr=sys.stderr,
            text=True
        )
        
        print("\n" + "-" * 60)
        
        # Check if the post was successful
        if result.returncode == 0:
            print(f"✓ Successfully posted: {movie}")
            mark_as_posted(movie_line)
        else:
            print(f"✗ Failed to post. Return code: {result.returncode}")
            sys.exit(1)
            
    except ValueError as e:
        print(f"Invalid format in line: {movie_line}")
        print("Expected format: 'Movie Name (Year), start_time-end_time [optional_date]'")
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()