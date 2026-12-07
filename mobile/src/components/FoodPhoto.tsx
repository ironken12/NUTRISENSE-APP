import React from 'react';
import { Image, View } from 'react-native';

import { useAuth } from '../lib/auth';
import { FOOD_PHOTOS } from '../lib/foodPhotos';
import { colors, radius } from '../theme';
import { Text } from './Text';

/** An example photo of a dish (a similar dish from Wikimedia Commons, not the exact recipe), or nothing when the
 *  dish has none. `credit` shows the author and licence under the photo, as the photo's licence asks. */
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
        accessibilityLabel={t('examplePhoto')}
        resizeMode="cover"
        style={{ width: width ?? '100%', height, borderRadius: rounded ? radius.md : 0, backgroundColor: colors.line }}
      />
      {credit && <PhotoCredit dish={dish} />}
    </View>
  );
}

/** "Example photo · author · licence · Wikimedia Commons", the attribution the photo's licence asks for. */
export function PhotoCredit({ dish }: { dish: string }) {
  const { t } = useAuth();
  const p = FOOD_PHOTOS[dish];
  if (!p) return null;
  return (
    <Text style={{ fontSize: 11, color: colors.muted, marginTop: 4 }} numberOfLines={2}>
      {t('examplePhoto')} · {p.author} · {p.license} · Wikimedia Commons
    </Text>
  );
}

export const hasFoodPhoto = (dish: string) => dish in FOOD_PHOTOS;
