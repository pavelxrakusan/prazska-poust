# Licence assetů

Každý asset: název, autor, licence, URL, úpravy.

## Poly Haven (textury terénu)

- Autor: Poly Haven a přispěvatelé, licence **CC0 1.0** (bez nutnosti uvádět autora), https://polyhaven.com/license
- Použití: `assets/textures/` (mapy diffuse a normal GL, 1K zmenšeno na 512 px, JPG/WebP), stahuje `tools/fetch_textures.py`.
- Úpravy: pouze zmenšení (Lanczos) a překódování; zdroje, sha256 a velikosti v `assets/textures/MANIFEST.json`.
- Sady:
  - `sand_01`: https://polyhaven.com/a/sand_01
  - `grass_ground`: https://polyhaven.com/a/grass_ground
  - `dry_mud_field_001`: https://polyhaven.com/a/dry_mud_field_001
  - `asphalt_02`: https://polyhaven.com/a/asphalt_02
  - `concrete_floor_worn_001`: https://polyhaven.com/a/concrete_floor_worn_001
  - `gravelly_sand`: https://polyhaven.com/a/gravelly_sand

## 3D modely jednotek (`assets/models/`)

Stáhl `tools/fetch_models.py` dne 2026-12-01 z poly.pizza (GLB, beze změn). Zdroj, autor, licence, sha256, počty trojúhelníků a jména uzlů a materiálů každého souboru jsou v `assets/models/MANIFEST.json`.

- **Quaternius** (https://quaternius.com/): `tank`, `htank`, `scout`, `truck`, `soldier`. Stránky modelů na poly.pizza je označují „Public Domain (CC0)“. Quaternius Asset License v1.0 (aktualizace 2026-08-28, https://quaternius.com/license.html) uvádí, že uvedení autora není povinné, a zakazuje šířit samotné soubory modelů mimo hotový produkt. Do repozitáře proto patří jen tyto vybrané modely používané ve hře, nikdy celé balíky ani původní soubory. Rozhodnutí o riziku: Pavel, 2026-12-01.
  - `tank`: https://poly.pizza/m/jWS1CLA0RO, `htank`: https://poly.pizza/m/uYHpj7lz1J (Animated Tanks Pack)
  - `scout`: https://poly.pizza/m/xsMtZhBkxL (SUV)
  - `truck`: https://poly.pizza/m/cXw6oiFtZ8
  - `soldier`: https://poly.pizza/m/Btfn3G5Xv4 (SWAT, animace)
- **kazuma**, `heli`: CC0 (Public Domain), https://poly.pizza/m/EQJ2MECUbx
- **NateGazzard**, `drone`: **CC BY 3.0, nutné uvést autora** (poly.pizza: „Creative Commons Attribution“), https://poly.pizza/m/DNbUoMtG3H. Uvést ve hře v menu u zdrojů dat.
