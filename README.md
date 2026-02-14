## Discord Location Search Bot
A Discord bot that allows users to search for nearby places based on their location (latitude, longitude, or landmark), using Google Maps API. Users can filter results by distance and rating.


#### Function
- Search for nearby places based on the user's input of latitude, longitude, or landmark.
- Set a distance radius and a minimum rating threshold.

#### Setup
Before running the bot, you'll need to update the API keys in the code.

#### API Keys to be updated:
You can get your **Google Maps API Key** from the Google Cloud Console, and your **Discord Bot Token** from the Discord Developer Portal.
```
GOOGLE_MAPS_API_KEY = ""
DISCORD_BOT_TOKEN = ""
```

#### Available Commands:
- `^help` - Show all available commands
- `^location_set <address>` - Set your location
- `^location_check` - Show your current location
- `^find <keyword> <distance (m)>` - Search for places within the specified distance from your location
- `^find <keyword> <rating>` - Search for places with a specified rating from your location
- `^find <keyword> <distance (m)> <rating>` - Search for places within the specified distance and rating from your location
