# Icône de l'intégration

`brewtools-cloud-icon.svg` est un dessin original du projet : une cuve de brassage, sa vapeur et un petit contrôleur. Il ne reproduit aucun logo Brewtools ou Home Assistant. Il est distribué sous la licence MIT du dépôt, copyright 2026 Brewers Social Club.

Les exports PNG transparents sont livrés dans `custom_components/brewtools_cloud/brand/` :

- `icon.png` : 256 × 256 pixels ;
- `icon@2x.png` : 512 × 512 pixels.

Ces dimensions suivent les [spécifications officielles Home Assistant](https://github.com/home-assistant/brands#image-specification). Le [dossier `brand` d'une intégration personnalisée](https://contributors.home-assistant.io/core/integrations/file-structure/#brand-images-in-custom-integrations) permet de distribuer les images avec l'intégration.

Pour régénérer les exports depuis la racine du dépôt avec Inkscape :

```bash
inkscape docs/assets/brewtools-cloud-icon.svg --export-filename=custom_components/brewtools_cloud/brand/icon.png --export-width=256 --export-height=256
inkscape docs/assets/brewtools-cloud-icon.svg --export-filename=custom_components/brewtools_cloud/brand/icon@2x.png --export-width=512 --export-height=512
```
