import { useEffect, useState } from 'react';
import { ActivityIndicator, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import i18n, { LANGUAGES } from './src/i18n';
import { AuthProvider, useAuth } from './src/auth/AuthContext';
import { getSavedLanguage } from './src/storage/tokens';
import { LanguageScreen } from './src/screens/LanguageScreen';
import { WelcomeScreen } from './src/screens/WelcomeScreen';
import { LoginScreen } from './src/screens/LoginScreen';
import { OtpScreen } from './src/screens/OtpScreen';
import { HomeScreen } from './src/screens/HomeScreen';
import { CaptureScreen } from './src/screens/CaptureScreen';
import { ConfirmScreen } from './src/screens/ConfirmScreen';
import { MoneyScreen } from './src/screens/MoneyScreen';
import { AddExpenseScreen } from './src/screens/AddExpenseScreen';
import { SettingsScreen } from './src/screens/SettingsScreen';
import { IncidentsScreen } from './src/screens/IncidentsScreen';
import { IncidentWizardScreen } from './src/screens/IncidentWizardScreen';
import { colors } from './src/theme';

const Stack = createNativeStackNavigator();
const queryClient = new QueryClient();
const options = { headerShown: false };

function Routes() {
  const { status } = useAuth();
  const [langReady, setLangReady] = useState(false);
  const [hasLanguage, setHasLanguage] = useState(false);

  useEffect(() => {
    getSavedLanguage().then(async (lng) => {
      if (LANGUAGES.includes(lng)) {
        await i18n.changeLanguage(lng);
        setHasLanguage(true);
      }
      setLangReady(true);
    });
  }, []);

  if (status === 'loading' || !langReady) {
    return (
      <View style={{ flex: 1, justifyContent: 'center', backgroundColor: colors.bg }}>
        <ActivityIndicator size="large" color={colors.primary} />
      </View>
    );
  }

  return (
    <Stack.Navigator screenOptions={options} initialRouteName={status === 'signedIn' ? 'Home' : hasLanguage ? 'Welcome' : 'Language'}>
      {status === 'signedIn' ? (
        <>
          <Stack.Screen name="Home" component={HomeScreen} />
          <Stack.Screen name="Capture" component={CaptureScreen} />
          <Stack.Screen name="Confirm" component={ConfirmScreen} />
          <Stack.Screen name="Money" component={MoneyScreen} />
          <Stack.Screen name="AddExpense" component={AddExpenseScreen} />
          <Stack.Screen name="Settings" component={SettingsScreen} />
          <Stack.Screen name="Incidents" component={IncidentsScreen} />
          <Stack.Screen name="IncidentWizard" component={IncidentWizardScreen} />
        </>
      ) : (
        <>
          <Stack.Screen name="Language" component={LanguageScreen} />
          <Stack.Screen name="Welcome" component={WelcomeScreen} />
          <Stack.Screen name="Login" component={LoginScreen} />
          <Stack.Screen name="Otp" component={OtpScreen} />
        </>
      )}
    </Stack.Navigator>
  );
}

export default function App() {
  return (
    <SafeAreaProvider>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <NavigationContainer>
            <Routes />
          </NavigationContainer>
          <StatusBar style="dark" />
        </AuthProvider>
      </QueryClientProvider>
    </SafeAreaProvider>
  );
}
