# AgriSetu AI – Mobile app (React Native + Expo SDK 57)

One app for three roles: **Farmer**, **Landowner**, **Admin**. Runs on Android, iOS and the web.

## Run

```bash
cd mobile
npm install
cp .env.example .env          # set EXPO_PUBLIC_API_URL to your backend
npx expo start                # press w (web), a (Android emulator) or scan the QR with Expo Go
```
Backend URL from the device: Android emulator `http://10.0.2.2:8000`, iOS simulator / web `http://localhost:8000`, real phone `http://<your-PC-LAN-IP>:8000` (same Wi-Fi).

Demo logins (seeded by the backend): `farmer@demo.in` / `owner@demo.in` with `Demo@1234`, admin `admin@agrisetu.in` / `Admin@12345` – or tap the demo buttons on the login screen.

**Maps:** Expo Go includes react-native-maps. For a store/dev build add `GOOGLE_MAPS_ANDROID_KEY` / `GOOGLE_MAPS_IOS_KEY` to `.env` (read by `app.config.js`) and build with `npx eas-cli@latest build`. The web version shows a Google Maps embed.

## Screens

| Role | Screens |
|---|---|
| All | Login, Register (role + language), Notifications, Land details (map, soil card, AI match, weather, AI plan), AI farm-plan result, Agreement (accept, PDF, expenses, harvest settlement), Report a problem |
| Farmer | Dashboard (stats + AI-recommended lands), Find Land (filters, near me, list/map), AI Planner (any plot), Deals (requests + agreements), Profile (preferences used for matching) |
| Landowner | Dashboard (earnings), My Lands (+ add/edit with GPS pin, soil card, photos), Requests (accept/decline with AI plan), Agreements, Profile |
| Admin | Dashboard (users, lands, agreements, crop distribution), Users (activate/deactivate), Lands (moderate), Complaints (resolve), Logs (agreements, requests, AI plans, audit log) |

## Code layout

```
src/app/            routes (Expo Router) – _layout.tsx guards screens by role with Stack.Protected
  farmer/ owner/ admin/   role tab bars
  land/[id] plan request/[id] agreement/[id] land-form notifications complaint login register
src/components/     ui kit, PlanView (AI result), LandCard, LandMap(.web), WeatherCard, DealsList …
src/lib/            api client, auth (token in SecureStore / localStorage on web), types, i18n (en/hi)
```

Checks: `npx tsc --noEmit` and `npx eslint src` pass; `npx expo export --platform web` builds. `e2e/app.e2e.py` (Playwright) runs 95 checks across every screen of all three roles, the full leasing flow, Hindi labels and 360/768/1280 px layouts against the real backend – see `../run_all_tests.sh`.
