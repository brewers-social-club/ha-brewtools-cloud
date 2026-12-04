# Changelog

## 0.1.0 — 2026-12-04

Première publication communautaire pour le Brewtools B150 Pro via Brewtools Cloud.

- Configuration graphique en français et en anglais, sélection de l'appareil et réauthentification.
- 22 entités : températures, état de fonctionnement, connexion, autorisation distante, chauffe, pompe, consigne et régulation.
- Lecture du Cloud toutes les 20 secondes par défaut, intervalle réglable.
- Commandes conditionnées par une télémétrie récente, l'autorisation distante et l'écran de fonctionnement manuel.
- Envoi unique des commandes et confirmation par une nouvelle télémétrie ; aucune restauration automatique des sorties au démarrage.
- Diagnostics expurgés des identifiants et secrets.
- Installation depuis un dépôt personnalisé HACS / Marketplace et installation manuelle.
- Licence MIT, documentation du protocole observé, tests automatisés et vérifications GitHub Actions.

### Validation et limites

Suite complète validée avec Home Assistant 2026.10.4 ; client et entités également vérifiés avec Home Assistant 2026.12.0. Voir [VALIDATION.md](VALIDATION.md).

Version expérimentale fondée sur l'interface web interne de Brewtools Cloud. Celsius uniquement ; consigne de 10 à 90 °C ; commandes pendant le fonctionnement manuel. Les recettes et le départ différé ne sont pas pilotés par cette version.

Aucune commande physique n'a été exécutée pendant le développement. La connexion du client Python avec un compte réel et l'essai des commandes sur le matériel restent à valider après installation.
