# mobile

React Native + Expo SDK 58 app (owner: Zeeshan).

**Needs an Expo development build (`npx expo run:android`), not Expo Go.** The Kotlin notification module (phase 2) is native code.

```bash
cd mobile
cp .env.example .env      # EXPO_PUBLIC_API_URL: 10.0.2.2 for the Android emulator, your LAN IP on a real phone
npm install
npx expo run:android      # development build
npm test                  # jest-expo
```

## What exists
- Onboarding: language (English, Hindi, Telugu) -> welcome -> email login -> 6-digit code -> Home (placeholder).
- `src/api/api.js`: fetch wrapper that attaches the token and refreshes it once on a 401 (one refresh shared by parallel requests); a failed refresh signs the user out.
- Tokens in `expo-secure-store` only. Errors come back as codes and are shown as plain-language text per language.
- Buttons and fields are at least 48 dp, labelled for TalkBack, and layouts scroll for large fonts.

Hindi and Telugu strings are first drafts: have a native speaker review them before the pilot.

## Layout
`src/screens` (by area), `src/api`, `src/components`, `src/i18n`, `src/storage`, `src/auth`, `modules/gig-notifications` (Kotlin + config plugin, Android only, phase 2).
