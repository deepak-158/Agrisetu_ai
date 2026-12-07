// Adds the Google Maps keys from environment variables at build time (never commit keys).
// GOOGLE_MAPS_ANDROID_KEY / GOOGLE_MAPS_IOS_KEY  ->  react-native-maps config plugin
module.exports = ({ config }) => ({
  ...config,
  plugins: [
    ...config.plugins,
    [
      'react-native-maps',
      {
        androidGoogleMapsApiKey: process.env.GOOGLE_MAPS_ANDROID_KEY,
        iosGoogleMapsApiKey: process.env.GOOGLE_MAPS_IOS_KEY,
      },
    ],
  ],
});
