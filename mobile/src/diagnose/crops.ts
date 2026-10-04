// Crop tile photos (Design System 5): one PlantVillage healthy leaf per crop, cropped square, 192 px.
import type { ImageSourcePropType } from 'react-native';
import type { Crop } from '@shared/types';

export const CROPS: readonly Crop[] = ['tomato', 'potato', 'maize'];

export const CROP_IMAGE: Record<Crop, ImageSourcePropType> = {
  tomato: require('../../assets/images/crops/tomato.jpg'),
  potato: require('../../assets/images/crops/potato.jpg'),
  maize: require('../../assets/images/crops/maize.jpg'),
};
