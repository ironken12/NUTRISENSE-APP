import type { ImageSourcePropType } from 'react-native';

/** Example photos of the recipe dishes (similar dishes from Wikimedia Commons, free licences), by recipe key.
 *  Generated; credits in docs/FOOD_PHOTO_CREDITS.md. A dish without a photo shows its food emojis. */
export const FOOD_PHOTOS: Record<string, { src: ImageSourcePropType; author: string; license: string }> = {};
