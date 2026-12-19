# mobile

React Native + Expo app (owner: Zeeshan). Light skeleton: finish with `npx create-expo-app` merge or add `App.js` when starting week 1.

**Needs an Expo development build (`npx expo run:android`), not Expo Go** - the Kotlin notification module is native code.

Layout: `src/screens` (by area), `src/api` (fetch client, token refresh), `src/components`, `src/i18n` (en, hi, te), `src/storage` (secure tokens, offline queue), `modules/gig-notifications` (Kotlin + config plugin, Android only).

Conventions: TanStack Query for server state; tokens in expo-secure-store; WebViews only to the portal host; large-font and TalkBack friendly.
