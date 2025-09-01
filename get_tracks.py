import os
import json
import pandas as pd
import requests
from typing import List, Dict, Optional
import time

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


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
        self.BASE_URL = "https://api.spotify.com/v1"

    def get_auth_url(self) -> str:
        scopes = [
            "user-read-recently-played",
            "user-top-read",
            "user-library-read",
            "playlist-read-private",
        ]
        scope_string = "%20".join(scopes)
        return (
            f"https://accounts.spotify.com/authorize?"
            f"client_id={self.client_id}&response_type=code&"
            f"redirect_uri={self.redirect_uri}&scope={scope_string}"
        )

    def get_access_token(self, auth_code: str) -> bool:
        data = {
            "grant_type": "authorization_code",
            "code": auth_code,
            "redirect_uri": self.redirect_uri,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
        }
        response = requests.post("https://accounts.spotify.com/api/token", data=data)
        if response.status_code == 200:
            token_data = response.json()
            self.access_token = token_data["access_token"]
            return True
        return False

    def _make_request(self, endpoint: str, params: Dict) -> Optional[Dict]:
        if not self.access_token:
            return None
        headers = {"Authorization": f"Bearer {self.access_token}"}
        response = requests.get(
            f"{self.BASE_URL}/{endpoint}", headers=headers, params=params
        )

        if response.status_code == 200:
            return response.json()
        elif response.status_code == 429:
            time.sleep(int(response.headers.get("Retry-After", 1)))
            return self._make_request(endpoint, params)
        return None

    def get_recently_played(self, limit: int = 50) -> List[Dict]:
        tracks = []
        params = {"limit": min(limit, 50)}

        while len(tracks) < limit:
            data = self._make_request("me/player/recently-played", params)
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
        data = self._make_request(
            "me/top/tracks", {"time_range": time_range, "limit": min(limit, 50)}
        )
        return (
            [self._extract_track_info(track) for track in data.get("items", [])]
            if data
            else []
        )

    def _extract_track_info(self, track: Dict) -> Dict:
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
        print("Collecting Spotify data...")

        user_data = {
            "recently_played": self.get_recently_played(100),
            "top_tracks_short": self.get_top_tracks("short_term", 50),
            "top_tracks_medium": self.get_top_tracks("medium_term", 50),
            "top_tracks_long": self.get_top_tracks("long_term", 50),
        }

        with open(save_path, "w") as f:
            json.dump(user_data, f, indent=2)

        print(f"Data saved to {save_path}")
        return user_data

    def create_dataset(
        self,
        data_path: str = "spotify_data.json",
        output_path: str = "tracks_dataset.csv",
    ) -> pd.DataFrame:
        with open(data_path, "r") as f:
            data = json.load(f)

        tracks_list = []

        for track in data["recently_played"]:
            track_row = track.copy()
            track_row["source"] = "recently_played"
            tracks_list.append(track_row)

        for category in ["top_tracks_short", "top_tracks_medium", "top_tracks_long"]:
            for track in data[category]:
                track_row = track.copy()
                track_row["source"] = category
                tracks_list.append(track_row)

        df = pd.DataFrame(tracks_list).drop_duplicates(subset=["id"])
        df.to_csv(output_path, index=False)

        print(f"Dataset created: {len(df)} unique tracks")
        return df


def main():
    CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
    CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")

    if not CLIENT_ID or not CLIENT_SECRET:
        print("Set SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET in .env file")
        return

    collector = SpotifyDataCollector(CLIENT_ID, CLIENT_SECRET)

    print("Authorization URL:")
    print(collector.get_auth_url())
    print("\nCopy the 'code' parameter from the redirect URL after authorization")

    auth_code = input("Enter authorization code: ").strip()

    if collector.get_access_token(auth_code):
        print("Authentication successful!")
        user_data = collector.collect_user_data()
        df = collector.create_dataset()

        total_tracks = sum(
            len(user_data[key]) for key in user_data if key != "audio_features"
        )
        print(f"Complete! {total_tracks} total tracks, {len(df)} unique")
    else:
        print("Authentication failed")


if __name__ == "__main__":
    main()
