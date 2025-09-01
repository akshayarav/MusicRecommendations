import os
import json
import pandas as pd
import requests
from typing import List, Dict, Optional
import time

# Try to load environment variables from .env file
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    print("Note: python-dotenv not installed. Using system environment variables.")


class SpotifyDataCollector:
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        redirect_uri: str = "http://127.0.0.1:8888/callback",
    ):
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.access_token = None
        self.refresh_token = None

        self.BASE_URL = "https://api.spotify.com/v1"

    def get_auth_url(self) -> str:
        """Generate the authorization URL for Spotify OAuth"""
        scopes = [
            "user-read-recently-played",
            "user-top-read",
            "user-library-read",
            "playlist-read-private",
        ]
        scope_string = "%20".join(scopes)

        auth_url = (
            "https://accounts.spotify.com/authorize?"
            f"client_id={self.client_id}&"
            f"response_type=code&"
            f"redirect_uri={self.redirect_uri}&"
            f"scope={scope_string}"
        )
        return auth_url

    def get_access_token(self, auth_code: str) -> bool:
        """Exchange authorization code for access token"""
        token_url = "https://accounts.spotify.com/api/token"

        data = {
            "grant_type": "authorization_code",
            "code": auth_code,
            "redirect_uri": self.redirect_uri,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
        }

        response = requests.post(token_url, data=data)

        if response.status_code == 200:
            token_data = response.json()
            self.access_token = token_data["access_token"]
            self.refresh_token = token_data["refresh_token"]
            return True
        else:
            print(f"Error getting access token: {response.status_code}")
            print(f"Response: {response.text}")
            return False

    def _make_request(self, endpoint: str, params: Dict) -> Optional[Dict]:
        """Make authenticated request to Spotify API"""
        if not self.access_token:
            print("No access token available")
            return None

        headers = {"Authorization": f"Bearer {self.access_token}"}
        url = f"{self.BASE_URL}/{endpoint}"

        response = requests.get(url, headers=headers, params=params)

        if response.status_code == 200:
            return response.json()
        elif response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", 1))
            print(f"Rate limited. Waiting {retry_after} seconds...")
            time.sleep(retry_after)
            return self._make_request(endpoint, params)
        else:
            print(f"API request failed: {response.status_code} - {response.text}")
            return None

    def get_recently_played(self, limit: int = 50) -> List[Dict]:
        """Get recently played tracks"""
        tracks = []
        endpoint = "me/player/recently-played"
        params = {"limit": min(limit, 50)}

        while len(tracks) < limit:
            data = self._make_request(endpoint, params)
            if not data or not data.get("items"):
                break

            for item in data["items"]:
                track_info = self._extract_track_info(item["track"])
                track_info["played_at"] = item["played_at"]
                tracks.append(track_info)

            if len(data["items"]) < 50 or not data.get("next"):
                break

            params["before"] = data["cursors"]["before"]

        return tracks[:limit]

    def get_top_tracks(
        self, time_range: str = "medium_term", limit: int = 50
    ) -> List[Dict]:
        """Get user's top tracks (short_term, medium_term, long_term)"""
        endpoint = "me/top/tracks"
        params = {"time_range": time_range, "limit": min(limit, 50)}

        data = self._make_request(endpoint, params)
        if not data:
            return []

        tracks = []
        for track in data.get("items", []):
            track_info = self._extract_track_info(track)
            tracks.append(track_info)

        return tracks

    def get_audio_features(self, track_ids: List[str]) -> List[Dict]:
        """Get audio features for multiple tracks"""
        if not track_ids:
            print("No track IDs provided for audio features")
            return []

        features = []
        batch_size = 100

        for i in range(0, len(track_ids), batch_size):
            batch_ids = track_ids[i : i + batch_size]
            ids_string = ",".join(batch_ids)

            endpoint = "audio-features"
            params = {"ids": ids_string}

            print(
                f"Requesting audio features for batch {i//batch_size + 1} ({len(batch_ids)} tracks)"
            )
            data = self._make_request(endpoint, params)

            if data and data.get("audio_features"):
                valid_features = [f for f in data["audio_features"] if f]
                features.extend(valid_features)
                print(f"Got {len(valid_features)} valid audio features from this batch")
            else:
                print(f"Failed to get audio features for batch {i//batch_size + 1}")

        print(f"Total audio features collected: {len(features)}")
        return features

    def get_track_details(self, track_ids: List[str]) -> List[Dict]:
        """Get detailed track information"""
        if not track_ids:
            return []

        tracks = []
        batch_size = 50

        for i in range(0, len(track_ids), batch_size):
            batch_ids = track_ids[i : i + batch_size]
            ids_string = ",".join(batch_ids)

            endpoint = "tracks"
            params = {"ids": ids_string}

            data = self._make_request(endpoint, params)
            if data and data.get("tracks"):
                for track in data["tracks"]:
                    if track:
                        track_info = self._extract_track_info(track)
                        tracks.append(track_info)

        return tracks

    def _extract_track_info(self, track: Dict) -> Dict:
        """Extract relevant information from track object"""
        return {
            "id": track["id"],
            "name": track["name"],
            "artists": [artist["name"] for artist in track["artists"]],
            "artist_ids": [artist["id"] for artist in track["artists"]],
            "album": track["album"]["name"],
            "album_id": track["album"]["id"],
            "release_date": track["album"]["release_date"],
            "duration_ms": track["duration_ms"],
            "popularity": track["popularity"],
            "explicit": track["explicit"],
            "preview_url": track.get("preview_url"),
            "external_urls": track["external_urls"]["spotify"],
        }

    def collect_user_data(self, save_path: str = "spotify_data.json") -> Dict:
        """Collect comprehensive user data and save to file"""
        print("Collecting your Spotify data...")

        user_data = {
            "recently_played": [],
            "top_tracks_short": [],
            "top_tracks_medium": [],
            "top_tracks_long": [],
            "audio_features": [],
        }

        print("Getting recently played tracks...")
        user_data["recently_played"] = self.get_recently_played(100)
        print(f"Found {len(user_data['recently_played'])} recently played tracks")

        print("Getting top tracks (short term)...")
        user_data["top_tracks_short"] = self.get_top_tracks("short_term", 50)
        print(f"Found {len(user_data['top_tracks_short'])} short-term top tracks")

        print("Getting top tracks (medium term)...")
        user_data["top_tracks_medium"] = self.get_top_tracks("medium_term", 50)
        print(f"Found {len(user_data['top_tracks_medium'])} medium-term top tracks")

        print("Getting top tracks (long term)...")
        user_data["top_tracks_long"] = self.get_top_tracks("long_term", 50)
        print(f"Found {len(user_data['top_tracks_long'])} long-term top tracks")

        # Collect all unique track IDs
        all_track_ids = set()
        for category in [
            "recently_played",
            "top_tracks_short",
            "top_tracks_medium",
            "top_tracks_long",
        ]:
            for track in user_data[category]:
                all_track_ids.add(track["id"])

        all_track_ids = list(all_track_ids)
        print(f"Getting audio features for {len(all_track_ids)} unique tracks...")
        user_data["audio_features"] = self.get_audio_features(all_track_ids)

        # Save data
        with open(save_path, "w") as f:
            json.dump(user_data, f, indent=2)

        print(f"Data saved to {save_path}")
        return user_data

    def create_dataset(
        self,
        data_path: str = "spotify_data.json",
        output_path: str = "tracks_dataset.csv",
    ) -> pd.DataFrame:
        """Create a clean dataset from collected data"""
        with open(data_path, "r") as f:
            data = json.load(f)

        tracks_list = []
        audio_features_dict = {af["id"]: af for af in data["audio_features"] if af}

        print(f"Audio features available for {len(audio_features_dict)} tracks")

        # Process recently played tracks
        for track in data["recently_played"]:
            track_row = track.copy()
            track_row["source"] = "recently_played"

            # Add audio features if available
            if track["id"] in audio_features_dict:
                af = audio_features_dict[track["id"]]
                track_row.update(
                    {
                        "danceability": af.get("danceability"),
                        "energy": af.get("energy"),
                        "key": af.get("key"),
                        "loudness": af.get("loudness"),
                        "mode": af.get("mode"),
                        "speechiness": af.get("speechiness"),
                        "acousticness": af.get("acousticness"),
                        "instrumentalness": af.get("instrumentalness"),
                        "liveness": af.get("liveness"),
                        "valence": af.get("valence"),
                        "tempo": af.get("tempo"),
                        "time_signature": af.get("time_signature"),
                    }
                )
            else:
                # Add None values for audio features if not available
                track_row.update(
                    {
                        "danceability": None,
                        "energy": None,
                        "key": None,
                        "loudness": None,
                        "mode": None,
                        "speechiness": None,
                        "acousticness": None,
                        "instrumentalness": None,
                        "liveness": None,
                        "valence": None,
                        "tempo": None,
                        "time_signature": None,
                    }
                )

            tracks_list.append(track_row)

        # Process top tracks
        for category in ["top_tracks_short", "top_tracks_medium", "top_tracks_long"]:
            for track in data[category]:
                track_row = track.copy()
                track_row["source"] = category

                # Add audio features if available
                if track["id"] in audio_features_dict:
                    af = audio_features_dict[track["id"]]
                    track_row.update(
                        {
                            "danceability": af.get("danceability"),
                            "energy": af.get("energy"),
                            "key": af.get("key"),
                            "loudness": af.get("loudness"),
                            "mode": af.get("mode"),
                            "speechiness": af.get("speechiness"),
                            "acousticness": af.get("acousticness"),
                            "instrumentalness": af.get("instrumentalness"),
                            "liveness": af.get("liveness"),
                            "valence": af.get("valence"),
                            "tempo": af.get("tempo"),
                            "time_signature": af.get("time_signature"),
                        }
                    )
                else:
                    # Add None values for audio features if not available
                    track_row.update(
                        {
                            "danceability": None,
                            "energy": None,
                            "key": None,
                            "loudness": None,
                            "mode": None,
                            "speechiness": None,
                            "acousticness": None,
                            "instrumentalness": None,
                            "liveness": None,
                            "valence": None,
                            "tempo": None,
                            "time_signature": None,
                        }
                    )

                tracks_list.append(track_row)

        # Create DataFrame and remove duplicates
        df = pd.DataFrame(tracks_list)
        df = df.drop_duplicates(subset=["id"])
        df.to_csv(output_path, index=False)

        print(f"Dataset created with {len(df)} unique tracks")

        # Check audio features coverage
        if "danceability" in df.columns:
            audio_features_count = df["danceability"].notna().sum()
            print(f"Audio features coverage: {audio_features_count}/{len(df)} tracks")
        else:
            print("No audio features found in the dataset")

        return df


def main():
    """Example usage"""
    CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
    CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")

    if not CLIENT_ID or not CLIENT_SECRET:
        print(
            "Please set SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET in your .env file"
        )
        print("Get these from: https://developer.spotify.com/dashboard/applications")
        return

    collector = SpotifyDataCollector(CLIENT_ID, CLIENT_SECRET)

    print("1. Go to this URL to authorize the app:")
    print(collector.get_auth_url())
    print("\n2. After authorizing, copy the 'code' parameter from the redirect URL")
    print("   Note: The redirect will try to go to http://127.0.0.1:8888/callback")
    print("   This is expected to fail - just copy the 'code' from the URL")

    auth_code = input("Enter the authorization code: ").strip()

    if collector.get_access_token(auth_code):
        print("Successfully authenticated!")

        user_data = collector.collect_user_data()
        df = collector.create_dataset()

        print(f"\nData collection complete!")
        print(f"Recently played: {len(user_data['recently_played'])} tracks")
        print(
            f"Top tracks (all periods): {len(user_data['top_tracks_short']) + len(user_data['top_tracks_medium']) + len(user_data['top_tracks_long'])} tracks"
        )
        print(f"Unique tracks in dataset: {len(df)}")

    else:
        print("Authentication failed")


if __name__ == "__main__":
    main()
