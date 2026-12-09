import React from 'react';
import { Image, View } from 'react-native';

import { useAuth } from '../lib/auth';
import { FOOD_PHOTOS } from '../lib/foodPhotos';
import { colors, radius } from '../theme';
import { Text } from './Text';

/** A picture of a dish, or nothing when the dish has none: an example photo of a similar dish from Wikimedia Commons,
 *  or a realistic AI-generated picture of the dish. `credit` shows where the picture comes from under it (author and
 *  licence for a photo, as its licence asks; "AI image" for a generated one). */
export function FoodPhoto({ dish, height = 180, width, rounded = true, credit = false }: {
  dish: string; height?: number; width?: number; rounded?: boolean; credit?: boolean;
}) {
  const { t } = useAuth();
  const p = FOOD_PHOTOS[dish];
  if (!p) return null;
  return (
    <View>
      <Image
        source={p.src}
        accessibilityLabel={p.ai ? t('aiImage') : t('examplePhoto')}
        resizeMode="cover"
        style={{ width: width ?? '100%', height, borderRadius: rounded ? radius.md : 0, backgroundColor: colors.line }}
      />
      {credit && <PhotoCredit dish={dish} />}
    </View>
  );
}

/** "Example photo · author · licence · Wikimedia Commons", the attribution the photo's licence asks for,
 *  or "AI image · Canva AI" for an AI-generated picture. */
export function PhotoCredit({ dish }: { dish: string }) {
  const { t } = useAuth();
  const p = FOOD_PHOTOS[dish];
  if (!p) return null;
  return (
    <Text style={{ fontSize: 11, color: colors.muted, marginTop: 4 }} numberOfLines={2}>
      {p.ai ? `${t('aiImage')} · ${p.author}` : `${t('examplePhoto')} · ${p.author} · ${p.license} · Wikimedia Commons`}
    </Text>
  );
}

export const hasFoodPhoto = (dish: string) => dish in FOOD_PHOTOS;
