#!/usr/bin/env python3

import os
import sys
import subprocess
import re

# Configuration
MOVIE_DIR = "/mnt/nas/Media/Movies"
MOVIE_LIST_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "movie_timestamps.txt")

def get_movie_directories():
    """Scan the movie directory and return list of movie folders."""
    try:
        movies = [d for d in os.listdir(MOVIE_DIR)
                 if os.path.isdir(os.path.join(MOVIE_DIR, d))]
        return sorted(movies)
    except FileNotFoundError:
        print(f"Error: Movie directory not found at {MOVIE_DIR}")
        sys.exit(1)

def get_used_movies():
    """Get set of movies already in the timestamp file."""
    used = set()
    if not os.path.exists(MOVIE_LIST_PATH):
        return used

    with open(MOVIE_LIST_PATH, 'r') as f:
        for line in f:
            # Check both commented and uncommented lines
            clean_line = line.strip().lstrip('#').strip()
            if clean_line and ',' in clean_line:
                # Extract movie name (everything before first comma)
                movie_name = clean_line.split(',')[0].strip()
                used.add(movie_name)
    return used

def is_movie_used(movie_name, used_movies):
    """Check if a movie folder name matches any used movie."""
    # First try exact match
    if movie_name in used_movies:
        return True

    # Then try fuzzy match for edge cases
    movie_lower = movie_name.lower()
    for used in used_movies:
        used_lower = used.lower()
        if used_lower in movie_lower or movie_lower in used_lower:
            return True
    return False

def search_movies(movies, used_movies):
    """Interactive search through movie list."""
    print("\n" + "=" * 60)
    print("Search for a movie (type to filter, press Enter when done)")
    print("=" * 60)

    while True:
        search_term = input("\nSearch: ").strip()

        if not search_term:
            print("Please enter a search term or 'q' to quit")
            continue

        if search_term.lower() == 'q':
            sys.exit(0)

        # Filter movies based on search term (case-insensitive)
        filtered = [m for m in movies if search_term.lower() in m.lower()]

        if not filtered:
            print(f"No movies found matching '{search_term}'")
            continue

        print(f"\nFound {len(filtered)} movie(s):")
        for i, movie in enumerate(filtered, 1):
            if is_movie_used(movie, used_movies):
                # Red color for already used
                print(f"  {i}. \033[91m{movie} (already used)\033[0m")
            else:
                print(f"  {i}. {movie}")

        if len(filtered) == 1:
            movie_status = " (already used)" if is_movie_used(filtered[0], used_movies) else ""
            confirm = input(f"\nSelect '{filtered[0]}{movie_status}'? (y/n): ").strip().lower()
            if confirm == 'y':
                return filtered[0]
        else:
            choice = input(f"\nEnter number (1-{len(filtered)}) or refine search: ").strip()

            if choice.isdigit():
                idx = int(choice) - 1
                if 0 <= idx < len(filtered):
                    return filtered[idx]
                else:
                    print("Invalid selection")

def validate_timestamp(timestamp):
    """Validate timestamp format (MM:SS or HH:MM:SS)."""
    pattern = r'^(\d{1,2}:)?\d{1,2}:\d{2}$'
    return bool(re.match(pattern, timestamp))

def get_timestamp():
    """Get start and end timestamps from user."""
    print("\n" + "-" * 60)
    print("Enter timestamps (format: MM:SS or HH:MM:SS)")
    print("-" * 60)

    while True:
        start = input("Start time: ").strip()
        if not validate_timestamp(start):
            print("Invalid format. Use MM:SS or HH:MM:SS (e.g., 48:12 or 1:23:45)")
            continue
        break

    while True:
        end = input("End time: ").strip()
        if not validate_timestamp(end):
            print("Invalid format. Use MM:SS or HH:MM:SS (e.g., 48:30 or 1:24:00)")
            continue
        break

    return f"{start}-{end}"

def find_largest_file(directory):
    """Find the largest video file in directory."""
    files = [os.path.join(directory, f) for f in os.listdir(directory)
             if os.path.isfile(os.path.join(directory, f))]
    if not files:
        raise Exception(f"No files found in directory: {directory}")
    return max(files, key=os.path.getsize)

def check_duplicate(movie_name, used_movies):
    """Check if movie already exists in the file."""
    # Direct match
    if movie_name in used_movies:
        return True

    # Fuzzy match - check if any used movie name is contained in or contains the current movie
    movie_lower = movie_name.lower()
    for used in used_movies:
        used_lower = used.lower()
        # Check if either contains the other (handles folder name variations)
        if used_lower in movie_lower or movie_lower in used_lower:
            return True

    return False

def append_to_file(movie, timestamp):
    """Append the new entry to movie_timestamps.txt."""
    entry = f"{movie}, {timestamp}\n"

    with open(MOVIE_LIST_PATH, 'a') as f:
        f.write(entry)

    print(f"\n✓ Added to {MOVIE_LIST_PATH}:")
    print(f"  {entry.strip()}")

def add_movie_entry(movies, used_movies):
    """Process adding a single movie entry."""
    # Search and select movie
    selected_movie = search_movies(movies, used_movies)
    print(f"\n✓ Selected: {selected_movie}")

    # Verify directory exists
    movie_dir = os.path.join(MOVIE_DIR, selected_movie)
    if not os.path.exists(movie_dir):
        print(f"Error: Movie directory not found: {movie_dir}")
        return False

    # Check for duplicates and warn
    if check_duplicate(selected_movie, used_movies):
        print(f"\n⚠ Warning: '{selected_movie}' already exists in {MOVIE_LIST_PATH}")
        confirm = input("Continue anyway? (y/n): ").strip().lower()
        if confirm != 'y':
            print("Skipped.")
            return False

    # Play the full movie to find timestamps
    try:
        largest_file = find_largest_file(movie_dir)
        print(f"\nOpening movie in mpv...")
        print("(Use 'o' in mpv to show OSD with timestamp, close when done)")

        # Run mpv in background so terminal stays available
        subprocess.Popen(['mpv', largest_file],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL)
        print("Movie is playing in mpv. You can continue here...")
    except Exception as e:
        print(f"Error opening movie: {e}")

    # Get timestamps
    timestamp = get_timestamp()
    print(f"\n✓ Timestamp: {timestamp}")

    # Add immediately without confirmation
    append_to_file(selected_movie, timestamp)
    used_movies.add(selected_movie)  # Update the used set
    print("\n✓ Entry saved!")
    return True

def main():
    print("=" * 60)
    print("Movie Clip Entry Tool")
    print("=" * 60)

    # Open Letterboxd list first thing
    print("\nOpening Letterboxd list in browser...")
    subprocess.Popen(['xdg-open', 'https://letterboxd.com/cro_mag/list/pizza-friday-movies/by/shuffle/'],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL)

    # Get all available movies and used movies
    movies = get_movie_directories()
    used_movies = get_used_movies()

    print(f"\nFound {len(movies)} movies in {MOVIE_DIR}")
    if used_movies:
        print(f"({len(used_movies)} already in timestamp file)")

    # Main loop for adding multiple movies
    while True:
        add_movie_entry(movies, used_movies)

        # Ask if user wants to add another
        print("\n" + "=" * 60)
        another = input("Add another movie? (y/n): ").strip().lower()

        if another != 'y':
            print("\n✓ All done!")
            break

if __name__ == "__main__":
    main()