import type { ImageSourcePropType } from 'react-native';

/** Example photos of the recipe dishes (similar dishes from Wikimedia Commons, free licences), by recipe key.
 *  Generated; credits in docs/FOOD_PHOTO_CREDITS.md. A dish without a photo shows its food emojis. */
export const FOOD_PHOTOS: Record<string, { src: ImageSourcePropType; author: string; license: string }> = {
  bubur_ayam_wortel: { src: require('../../assets/food/bubur_ayam_wortel.jpg'), author: "Afrogindahood", license: "CC BY-SA 4.0" },
  bubur_hati_labu: { src: require('../../assets/food/bubur_hati_labu.jpg'), author: "Hyeon-Jeong Suk", license: "CC BY 2.0" },
  bubur_jagung_kelor: { src: require('../../assets/food/bubur_jagung_kelor.jpg'), author: "Ernesto Andrade", license: "CC BY 2.0" },
  bubur_kacang_hijau: { src: require('../../assets/food/bubur_kacang_hijau.jpg'), author: "Irhanz", license: "CC BY-SA 4.0" },
  bubur_labu_kacang_hijau: { src: require('../../assets/food/bubur_labu_kacang_hijau.jpg'), author: "Charles Haynes", license: "CC BY-SA 2.0" },
  bubur_tahu_wortel: { src: require('../../assets/food/bubur_tahu_wortel.jpg'), author: "Ramon FVelasquez", license: "CC BY-SA 3.0" },
  bubur_tempe_bayam: { src: require('../../assets/food/bubur_tempe_bayam.jpg'), author: "Supardisahabu", license: "CC BY-SA 4.0" },
  bubur_teri_kelor: { src: require('../../assets/food/bubur_teri_kelor.jpg'), author: "Midori", license: "CC BY-SA 3.0" },
  catemak_jagung: { src: require('../../assets/food/catemak_jagung.jpg'), author: "Blogger Eksis", license: "CC BY-SA 4.0" },
  jagung_bose_ikan: { src: require('../../assets/food/jagung_bose_ikan.jpg'), author: "REPUBLIKA", license: "CC BY-SA 4.0" },
  nasi_jagung_telur: { src: require('../../assets/food/nasi_jagung_telur.jpg'), author: "Sabil Khoer Al Munawar", license: "CC BY-SA 4.0" },
  nasi_kelor_telur: { src: require('../../assets/food/nasi_kelor_telur.jpg'), author: "Herryz", license: "CC BY-SA 4.0" },
  nasi_tim_hati: { src: require('../../assets/food/nasi_tim_hati.jpg'), author: "Midori", license: "CC BY 3.0" },
  pepaya_lumat: { src: require('../../assets/food/pepaya_lumat.jpg'), author: "Maksym Kozlenko", license: "CC BY-SA 4.0" },
  perkedel_tahu_kukus: { src: require('../../assets/food/perkedel_tahu_kukus.jpg'), author: "Pudding4brains at Dutch Wikipedia", license: "Public domain" },
  pisang_kerok: { src: require('../../assets/food/pisang_kerok.jpg'), author: "Personal Creations", license: "CC BY 2.0" },
  puree_ubi: { src: require('../../assets/food/puree_ubi.jpg'), author: "Deodora333", license: "CC BY-SA 4.0" },
  singkong_telur: { src: require('../../assets/food/singkong_telur.jpg'), author: "Bekti Iswahyuni", license: "CC BY-SA 4.0" },
  sup_ikan_kelor: { src: require('../../assets/food/sup_ikan_kelor.jpg'), author: "whologwhy", license: "CC BY 2.0" },
  sup_tahu_telur: { src: require('../../assets/food/sup_tahu_telur.jpg'), author: "Index Librorum Permissorum", license: "CC0" },
  telur_dadar_kelor: { src: require('../../assets/food/telur_dadar_kelor.jpg'), author: "Georgina Meneses", license: "CC BY-SA 4.0" },
  telur_orak_bayam: { src: require('../../assets/food/telur_orak_bayam.jpg'), author: "Viktorija N. Ivanov", license: "CC BY-SA 4.0" },
  tempe_tahu_kukus: { src: require('../../assets/food/tempe_tahu_kukus.jpg'), author: "Midori", license: "CC BY 3.0" },
  tim_ikan_labu: { src: require('../../assets/food/tim_ikan_labu.jpg'), author: "Midori", license: "CC BY 3.0" },
  tumis_daun_singkong_teri: { src: require('../../assets/food/tumis_daun_singkong_teri.jpg'), author: "Abdul Hanif Arromy", license: "CC BY 4.0" },
  tumis_tempe_kelor: { src: require('../../assets/food/tumis_tempe_kelor.jpg'), author: "mattjlc, Sentausa", license: "CC BY 2.0" },
  ubi_kacang: { src: require('../../assets/food/ubi_kacang.jpg'), author: "Indonesiagood", license: "CC BY 4.0" },
  ubi_tumbuk_telur_kelor: { src: require('../../assets/food/ubi_tumbuk_telur_kelor.jpg'), author: "J Doll", license: "CC BY 3.0" },
};
