import * as Location from 'expo-location';

import type { Coords } from './api';

/**
 * false en la versión web de `docker compose up`: los datos de ejemplo son de sucursales
 * cerca del Obelisco, así que se usa esa ubicación en vez de la del navegador.
 */
const USE_DEVICE_LOCATION = process.env.EXPO_PUBLIC_USE_DEVICE_LOCATION !== 'false';

/** Ubicación aproximada; null si el usuario no da permiso (el backend usa el Obelisco). */
export async function getCoords(): Promise<Coords | null> {
  if (!USE_DEVICE_LOCATION) return null;
  try {
    const { status } = await Location.requestForegroundPermissionsAsync();
    if (status !== 'granted') return null;
    const pos = await Location.getCurrentPositionAsync({
      accuracy: Location.Accuracy.Balanced,
    });
    return { lat: pos.coords.latitude, lon: pos.coords.longitude };
  } catch {
    return null;
  }
}
