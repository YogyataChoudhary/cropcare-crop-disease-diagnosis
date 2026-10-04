// ImageView (Design System 6, FR-A30): photo at full width, radius 28; segmented control below
// (Photo, Lesions, Heatmap; only the layers that exist). Tapping the image opens a full-screen viewer on
// `cameraDark` with pinch zoom. API images (`/files/...`) are loaded with the bearer header (TDD 7.3);
// local file URIs (the photo before upload) are shown as they are.
import { X } from 'lucide-react-native';
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  Animated, Image, Modal, PanResponder, Pressable, StyleSheet, View, type GestureResponderEvent,
  type ImageURISource, type StyleProp, type ViewStyle,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { imageSource } from '../api';
import { useI18n } from '../i18n';
import { color, icon, line, radius, target } from '../theme';
import { Text } from './Text';

export type ImageLayer = 'photo' | 'lesions' | 'heatmap';

export interface ImageViewProps {
  /** `/files/...` from the API, or a local `file://` URI. */
  photo: string;
  lesions?: string | null;
  heatmap?: string | null;
  initial?: ImageLayer;
  style?: StyleProp<ViewStyle>;
}

function source(uri: string): ImageURISource {
  return uri.startsWith('/') ? imageSource(uri) : { uri };
}

export function ImageView({ photo, lesions, heatmap, initial = 'photo', style }: ImageViewProps) {
  const { t } = useI18n();
  const layers = useMemo(() => {
    const l: { key: ImageLayer; uri: string }[] = [{ key: 'photo', uri: photo }];
    if (lesions) l.push({ key: 'lesions', uri: lesions });
    if (heatmap) l.push({ key: 'heatmap', uri: heatmap });
    return l;
  }, [photo, lesions, heatmap]);
  const [layer, setLayer] = useState<ImageLayer>(initial);
  const current = layers.find((l) => l.key === layer) ?? layers[0];
  const [aspect, setAspect] = useState(4 / 3);
  const [viewer, setViewer] = useState(false);

  useEffect(() => {
    let alive = true;
    const src = source(photo);
    const done = (w: number, h: number) => { if (alive && w > 0 && h > 0) setAspect(w / h); };
    if (src.headers) Image.getSizeWithHeaders(src.uri!, src.headers, done, () => {});
    else Image.getSize(src.uri!, done, () => {});
    return () => { alive = false; };
  }, [photo]);

  const label = t(`image.${current.key}`);
  return (
    <View style={[styles.wrap, style]}>
      <Pressable
        onPress={() => setViewer(true)}
        accessibilityRole="imagebutton"
        accessibilityLabel={label}
        accessibilityHint={t('image.openHint')}
      >
        <Image source={source(current.uri)} style={[styles.image, { aspectRatio: aspect }]} resizeMode="cover"
          accessibilityIgnoresInvertColors />
      </Pressable>
      {layers.length > 1 ? (
        <View style={styles.segmented} accessibilityRole="tablist">
          {layers.map((l) => {
            const on = l.key === current.key;
            return (
              <Pressable
                key={l.key}
                onPress={() => setLayer(l.key)}
                accessibilityRole="tab"
                accessibilityState={{ selected: on }}
                accessibilityLabel={t(`image.${l.key}`)}
                style={[styles.segment, on ? styles.segmentOn : null]}
              >
                <Text variant="label" weight={600} color={on ? color.ground : color.ink} align="center"
                  numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7}
                  style={styles.segmentText}>
                  {t(`image.${l.key}`)}
                </Text>
              </Pressable>
            );
          })}
        </View>
      ) : null}
      <ZoomViewer visible={viewer} uri={current.uri} label={label} onClose={() => setViewer(false)} />
    </View>
  );
}

function distance(e: GestureResponderEvent): number {
  const [a, b] = e.nativeEvent.touches;
  return Math.hypot(a.pageX - b.pageX, a.pageY - b.pageY);
}

/** Full-screen viewer on `cameraDark` with pinch zoom and pan (core PanResponder, no extra library). */
function ZoomViewer({ visible, uri, label, onClose }: { visible: boolean; uri: string; label: string; onClose: () => void }) {
  const { t } = useI18n();
  const scale = useRef(new Animated.Value(1)).current;
  const tx = useRef(new Animated.Value(0)).current;
  const ty = useRef(new Animated.Value(0)).current;
  const g = useRef({ scale: 1, x: 0, y: 0, startDist: 0, startScale: 1, startX: 0, startY: 0 }).current;

  const reset = () => {
    Object.assign(g, { scale: 1, x: 0, y: 0 });
    scale.setValue(1); tx.setValue(0); ty.setValue(0);
  };

  const responder = useRef(PanResponder.create({
    onStartShouldSetPanResponder: () => true,
    onMoveShouldSetPanResponder: () => true,
    onPanResponderGrant: (e) => {
      g.startScale = g.scale; g.startX = g.x; g.startY = g.y;
      g.startDist = e.nativeEvent.touches.length >= 2 ? distance(e) : 0;
    },
    onPanResponderMove: (e, s) => {
      if (e.nativeEvent.touches.length >= 2) {
        const d = distance(e);
        if (!g.startDist) { g.startDist = d; g.startScale = g.scale; return; }
        g.scale = Math.min(5, Math.max(1, g.startScale * (d / g.startDist)));
        scale.setValue(g.scale);
      } else if (g.scale > 1) {
        g.x = g.startX + s.dx; g.y = g.startY + s.dy;
        tx.setValue(g.x); ty.setValue(g.y);
      }
    },
    onPanResponderRelease: () => {
      g.startDist = 0;
      if (g.scale <= 1.01) {
        Object.assign(g, { scale: 1, x: 0, y: 0 });
        scale.setValue(1); tx.setValue(0); ty.setValue(0);
      }
    },
  })).current;

  return (
    <Modal visible={visible} animationType="fade" onRequestClose={() => { reset(); onClose(); }} statusBarTranslucent>
      <SafeAreaView style={styles.viewer} edges={['top', 'bottom']}>
        <View style={styles.viewerBar}>
          <Text variant="rowTitle" color={color.onDark} style={styles.viewerTitle}>{label}</Text>
          <Pressable
            onPress={() => { reset(); onClose(); }}
            accessibilityRole="button"
            accessibilityLabel={t('common.close')}
            style={styles.close}
          >
            <X size={icon.size} color={color.onDark} strokeWidth={icon.stroke} />
          </Pressable>
        </View>
        <View style={styles.stage} {...responder.panHandlers}>
          <Animated.Image
            source={source(uri)}
            resizeMode="contain"
            style={[styles.full, { transform: [{ translateX: tx }, { translateY: ty }, { scale }] }]}
            accessibilityLabel={label}
          />
        </View>
        <Text variant="meta" color={color.onDark} align="center" style={styles.hint}>{t('image.pinchHint')}</Text>
      </SafeAreaView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 10 },
  image: { width: '100%', borderRadius: radius.cardLg, backgroundColor: color.surfacePressed },
  segmented: {
    flexDirection: 'row', backgroundColor: color.surface, borderRadius: radius.pill, padding: 4, gap: 4,
  },
  segment: {
    flex: 1, minHeight: 48, borderRadius: radius.pill, alignItems: 'center', justifyContent: 'center',
    paddingHorizontal: 6,
  },
  segmentOn: { backgroundColor: color.ink },
  segmentText: { textTransform: 'none', letterSpacing: 0 },
  viewer: { flex: 1, backgroundColor: color.cameraDark },
  viewerBar: {
    flexDirection: 'row', alignItems: 'center', paddingHorizontal: 16, paddingVertical: 8, gap: 12,
    borderBottomWidth: 1, borderBottomColor: line.onDark,
  },
  viewerTitle: { flex: 1 },
  close: { width: target.tabItem - 10, height: target.tabItem - 10, alignItems: 'center', justifyContent: 'center' },
  stage: { flex: 1, overflow: 'hidden' },
  full: { flex: 1, width: '100%' },
  hint: { paddingVertical: 10 },
});
