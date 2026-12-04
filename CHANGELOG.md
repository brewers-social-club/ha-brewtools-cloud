# Changelog

## 0.2.3 — 2026-12-04

### Chargement pendant les commandes

- Indicateur de chargement centré et voile bloquant sur tout le panneau pendant une commande : les clics, le clavier et les envois multiples sont bloqués.
- Attente du succès du service Home Assistant et du retour correspondant réellement affiché, quel que soit l’ordre d’arrivée de ces événements.
- Mise à jour automatique du panneau, sans rechargement complet de la page ; aucune valeur affichée comme confirmée à l’avance.
- Attente bornée et erreur explicite sans renvoi de commande. Un appel de service encore en cours continue de bloquer les nouveaux envois après le délai d’interface.
- Message plus explicite lorsque la commande distante doit être réactivée sur le B150.
- Automatisation optionnelle de notification persistante Home Assistant lorsque le capteur d’autorisation est désactivé ; la notification disparaît lorsqu’il est à nouveau activé.
- Guide de gestion de l’autorisation distante. Aucun compte à rebours inventé ni renouvellement distant non vérifié.
- Les 23 entités et les commandes Cloud de la version 0.2.2 sont conservées.

## 0.2.2 — 2026-12-04

### Sonde de régulation Cuve / Pompe

- Nouveau sélecteur Home Assistant **Sonde de régulation**, avec les options `tank` et `pump` : **23 entités**, dont 7 commandes.
- Choix direct dans le panneau en cliquant sur le libellé CUVE/POMPE : **Cuve (Tank)** ou **Pompe (Pump)**.
- La commande reprend les actions observées du Cloud, `onTankCardClick` ou `onPumpCardClick`, sans supposer de correspondance numérique non documentée.
- La source déjà sélectionnée ne déclenche aucun envoi. Une source inconnue ou incohérente ne peut pas être changée depuis l’intégration.
- Un changement est confirmé seulement après une nouvelle télémétrie, une source affichée conforme et un identifiant de sonde corroboré ayant effectivement changé. Aucun affichage optimiste ni renvoi automatique.
- Le choix de température affichée (`primary_sensor`) demeure indépendant ; le panneau indique la sonde de régulation lorsqu’elle diffère de la sonde affichée.
- Le chargement Lovelace corrigé en 0.2.1 est conservé.

## 0.2.1 — 2026-12-04

### Chargement de la carte dans Home Assistant

- Enregistrement comme **ressource Lovelace de type module**, au lieu d’un script global `extra_module_url`. Cela confie le chargement de la carte au mécanisme de ressources Lovelace.
- Ajout ou mise à jour automatique de la ressource Brewtools lorsque les ressources sont gérées dans l’interface, sans remplacer les autres ressources ni les tableaux de bord.
- Ressources gérées en YAML : configuration manuelle documentée et message explicite ; aucun fichier utilisateur n’est modifié.
- URL et imports versionnés en `0.2.1` pour renouveler les fichiers JavaScript en cache.
- Guide de dépannage de l’erreur « Custom element doesn’t exist: brewtools-panel-card ».

## 0.2.0 — 2026-12-04

### Panneau de pilotage manuel

- Carte `custom:brewtools-panel-card` entièrement en français, inspirée de l'écran physique du B150 : fond anthracite brossé, grands chiffres, commandes bleues, voyants verts et curseurs métalliques.
- Carte et police embarquées dans l'intégration, chargement automatique dans Home Assistant et éditeur visuel.
- Détection des entités par leur registre et leur appareil, indépendante des noms personnalisés et des traductions.
- Lecture de la sonde active indiquée par le Cloud, consigne tactile, modes Auto/Empâtage/Manuel, chauffe et pompe.
- Pavé numérique tactile ; aucune commande pendant la saisie ou le déplacement du curseur, envoi à la validation seulement.
- Conversion de la consigne vers l'unité de l'entité Home Assistant si celle-ci est en Fahrenheit ; l'écran reste en Celsius.
- Minuterie du B150 en lecture seule et affichage alternatif des sondes retour/empâtage.
- Données périmées, connexion interrompue et aperçu d'édition : commandes bloquées ; aucune valeur optimiste après un envoi.
- Tableau de bord YAML prêt à importer et démonstration autonome avec données simulées.

La vue concerne uniquement le fonctionnement manuel. Les boutons latéraux naviguent dans le panneau local ; ils ne changent pas le mode de fonctionnement du B150. Les réglages de minuterie et de sonde de régulation restent sur la cuve.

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
