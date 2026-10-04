// A6 Framing guide and capture (FR-A23 to FR-A25, TDD 10.2): full-screen guide for the chosen plant part,
// "Take photo" (system camera) or "Choose from gallery". Location permission is asked before the camera
// opens; the fix is taken while the camera is open. The photo is resized (1,280 px long side, JPEG 85%)
// and kept in the flow; the analysing screen uploads it.
import { Redirect, router } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Alert, StyleSheet, View } from 'react-native';
import type { ImagePickerAsset } from 'expo-image-picker';
import { FramingGuide, Text } from '@/src/components';
import {
  askLocationPermission, pendingPhoto, pickPhoto, preparePhoto, uploadLocation, type LocationResult, type PickSource,
} from '@/src/diagnose/capture';
import { flow, useFlow } from '@/src/diagnose/flow';
import { useI18n } from '@/src/i18n';
import { color, line } from '@/src/theme';

export default function CaptureScreen() {
  const { t } = useI18n();
  const f = useFlow();
  const [busy, setBusy] = useState(false);
  const [preparing, setPreparing] = useState(false);
  const busyRef = useRef(false);

  const finish = async (asset: ImagePickerAsset, loc: Promise<LocationResult>) => {
    setPreparing(true);
    try {
      const photo = await preparePhoto(asset.uri);
      const l = await loc;
      flow.set({ photo, lat: l.lat, lon: l.lon, location: l.state, result: null });
      router.replace('/diagnose/analysing');
    } catch {
      Alert.alert(t('capture.failedTitle'), t('capture.failed'));
    } finally {
      setPreparing(false);
    }
  };

  // Android can destroy the activity while the camera is open: pick the photo up again.
  useEffect(() => {
    pendingPhoto().then((asset) => {
      if (asset && flow.get().crop) {
        void finish(asset, askLocationPermission().then(uploadLocation));
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!f.crop || !f.organ) return <Redirect href="/diagnose" />;

  const go = async (source: PickSource) => {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    try {
      const granted = await askLocationPermission();
      const loc = uploadLocation(granted);            // resolves while the camera or gallery is open
      const r = await pickPhoto(source);
      if (r.kind === 'ok') await finish(r.asset, loc);
      else if (r.kind === 'denied') Alert.alert(t('capture.cameraDeniedTitle'), t('capture.cameraDenied'));
      else if (r.kind === 'failed') Alert.alert(t('capture.failedTitle'), t('capture.failed'));
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  };

  return (
    <View style={styles.root}>
      <StatusBar style="light" />
      <FramingGuide
        organ={f.organ}
        busy={busy}
        onBack={() => (router.canGoBack() ? router.back() : router.replace('/diagnose'))}
        onTakePhoto={() => go('camera')}
        onChooseGallery={() => go('gallery')}
      />
      {preparing ? (
        <View style={styles.overlay} accessibilityLiveRegion="polite">
          <ActivityIndicator size="large" color={color.onDark} />
          <Text variant="rowTitle" color={color.onDark}>{t('capture.preparing')}</Text>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: color.cameraDark },
  overlay: {
    ...StyleSheet.absoluteFill, backgroundColor: line.scrimPhoto, alignItems: 'center', justifyContent: 'center', gap: 14,
  },
});
