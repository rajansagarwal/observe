"""
Music module for Spotify integration
"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def get_spotify_config():
    """
    Get Spotify configuration from environment variables.
    
    Returns:
        dict: Spotify configuration or error message
    """
    username = os.getenv('SPOTIFY_USERNAME')
    client_id = os.getenv('SPOTIFY_CLIENT_ID')
    client_secret = os.getenv('SPOTIFY_CLIENT_SECRET')
    
    # Fixed logic: Check if username is NOT set
    if not username:
        return "Error: SPOTIFY_USERNAME not set in environment/.env"
    
    if not client_id:
        return "Error: SPOTIFY_CLIENT_ID not set in environment/.env"
    
    if not client_secret:
        return "Error: SPOTIFY_CLIENT_SECRET not set in environment/.env"
    
    return {
        'username': username,
        'client_id': client_id,
        'client_secret': client_secret
    }

def initialize_spotify():
    """
    Initialize Spotify client with configuration.
    """
    config = get_spotify_config()
    
    if isinstance(config, str):  # Error message
        return config
    
    # Initialize Spotify client here
    return "Spotify client initialized successfully"