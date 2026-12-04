# Tableau de bord de pilotage Brewtools

La carte **Brewtools** est incluse à partir de la version **0.2.0** de l’intégration. Son interface est entièrement en français et reprend le style de l’écran physique du B150 : fond anthracite, grandes valeurs, commandes bleues, indicateurs verts et curseurs horizontaux.

Elle est consacrée au **fonctionnement manuel**. Les trois régulations de chauffe — **Auto**, **Empâtage** et **Manuel** — restent disponibles à l’intérieur de ce fonctionnement manuel.

![Panneau Brewtools en français, vue ordinateur](images/brewtools-panel-desktop.png)

*Capture du rendu réel de la carte, avec des données simulées. Un [aperçu sur mobile](images/brewtools-panel-mobile.png) est également disponible.*

Pour essayer l’interface, téléchargez la [démo autonome](preview/brewtools-panel-demo.html), puis ouvrez le fichier HTML dans votre navigateur. Ses données et commandes sont simulées ; elle fonctionne sans Home Assistant.

## Installation rapide

1. Installez ou mettez à jour l’intégration **Brewtools Cloud** vers la version **0.2.3** ou suivante pour disposer du choix de sonde et du chargement bloquant pendant les commandes.
2. **Redémarrez Home Assistant**, puis actualisez la page de votre navigateur.
3. Configurez votre compte et votre B150 dans **Paramètres → Appareils et services → Brewtools Cloud**, si ce n’est pas déjà fait.
4. Ouvrez votre tableau de bord en modification, choisissez **Ajouter une carte**, puis cherchez **Brewtools**.
5. Si un seul B150 est configuré, conservez la détection automatique. Pour plusieurs appareils, choisissez celui à afficher dans l’éditeur de la carte, puis enregistrez.

La carte et sa police sont livrées avec l’intégration. Une fois le compte et le B150 configurés, l’intégration enregistre automatiquement la carte parmi les ressources Lovelace gérées dans l’interface. L’installation ne demande aucune autre carte personnalisée. Si les ressources sont gérées en YAML, utilisez la configuration ci-dessous.

Pour une [installation manuelle](../README.md#installation-manuelle), copiez l’intégralité de `custom_components/brewtools_cloud`, en conservant **tout le dossier `frontend` et ses sous-dossiers**. Ils contiennent les fichiers de la carte et sa police.

### Ressources gérées en YAML

Si votre configuration utilise déjà `lovelace: resource_mode: yaml`, ajoutez cette entrée à sa liste `resources` existante dans `configuration.yaml` :

```yaml
lovelace:
  resource_mode: yaml
  resources:
    - url: /brewtools_cloud/brewtools-panel-card.js?v=0.2.3
      type: module
```

Conservez vos autres ressources et votre bloc `lovelace` existant. Rechargez les ressources Lovelace ou redémarrez Home Assistant, puis actualisez le navigateur. Cette entrée se place dans `configuration.yaml`, pas dans le YAML de la carte ni de la vue. L’intégration ne modifie pas les fichiers YAML de l’utilisateur.

### Configuration minimale en YAML

Dans une carte manuelle, collez simplement :

```yaml
type: custom:brewtools-panel-card
```

La carte identifie les entités de l’appareil dans Home Assistant. Il n’est pas nécessaire de recopier leurs noms ni de conserver leurs libellés d’origine.

### Tableau de bord sur toute la largeur

Le fichier [dashboards/brewtools.yaml](../dashboards/brewtools.yaml) fournit une vue complète. Pour l’utiliser dans un nouveau tableau de bord, ouvrez son éditeur de configuration brute et copiez le contenu du fichier.

```yaml
title: Brewtools
views:
  - title: Pilotage
    path: brewtools
    icon: mdi:gesture-tap
    type: panel
    cards:
      - type: custom:brewtools-panel-card
        show_status: true
```

Dans un tableau de bord existant, ajoutez uniquement la vue à sa liste `views` pour conserver les autres vues. Le type `panel` donne toute la largeur disponible à la carte ; sa disposition conserve les proportions de l’écran de référence.

## Lecture de l’écran

| Zone | Fonction |
| --- | --- |
| Grande température à gauche | Température de la sonde de régulation active, cuve ou pompe, lorsque le choix de sonde est réglé sur automatique. |
| Libellé CUVE/POMPE | Ouvre le choix de la **sonde de régulation** transmise au B150 : Cuve (Tank) ou Pompe (Pump). |
| Consigne en haut à droite | Température cible, réglable de **10 à 90 °C** par pas de **0,1 °C**. Cette zone est masquée en régulation de chauffe **Manuel**. |
| Régulation de chauffe | Sélection **Auto**, **Empâtage** ou **Manuel**. |
| Voyant et curseur de chauffe | Marche/arrêt de la chauffe ; pourcentage réglable lorsque la régulation est sur **Manuel**. |
| Voyant et curseur de pompe | Marche/arrêt de la pompe et réglage de son pourcentage. |
| Zone auxiliaire | Minuterie, température de retour ou température d’empâtage, selon l’affichage sélectionné. |
| Bandeau d’état | État de connexion et informations utiles au contrôle, lorsque l’option `show_status` est activée. |

Un pourcentage de chauffe ou de pompe représente le **réglage** reçu du Cloud. L’état marche/arrêt de la sortie est indiqué séparément. Un réglage peut donc rester affiché alors que la sortie est arrêtée.

Le contrôle distant doit être autorisé sur le B150 et la cuve doit afficher son écran de fonctionnement manuel. Les données doivent également être récentes. La carte s’appuie sur les conditions de disponibilité de l’intégration ; une commande indisponible ne peut pas être exécutée depuis le panneau.

## Attente pendant une commande

Lorsqu’une commande est envoyée, un voile avec un indicateur de chargement apparaît au centre du panneau. Ses commandes et sa navigation sont bloquées, y compris au clavier, jusqu’à ce que le service ait réussi et que le retour d’état correspondant soit affiché. Les autres pages de Home Assistant restent utilisables.

La mise à jour se fait automatiquement : il n’est pas nécessaire de recharger la page. Ouvrir un menu, consulter les températures ou choisir la sonde déjà active ne déclenche pas ce chargement.

Si le service renvoie une erreur ou si son retour tarde trop, le panneau l’explique et ne renvoie pas la commande. Si un appel reste en cours après le délai d’attente, les nouveaux envois restent bloqués jusqu’à sa fin, même lorsque la navigation du panneau est rendue disponible.

![Indicateur de chargement pendant une commande Brewtools](images/brewtools-panel-loading-desktop.png)

*Rendu de la carte avec des données et commandes simulées. Un [aperçu du chargement sur mobile](images/brewtools-panel-loading-mobile.png) est également disponible.*

## Autorisation de commande distante

L’état **Contrôle à distance autorisé** provient du B150. Lorsqu’il est désactivé, le panneau indique qu’il faut le réactiver sur le B150 et bloque les nouvelles commandes. Les lectures continuent tant que le Cloud fournit des données récentes.

Le [guide de l’autorisation distante](REMOTE_CONTROL.md) décrit les limites actuellement observées et l’import d’une automatisation optionnelle de notification. Aucun compte à rebours de 48 heures n’est calculé à partir du démarrage de Home Assistant : le début et la durée de la session distante ne sont pas connus de l’intégration.

## Choisir Tank ou Pump pour la consigne

![Choix de la sonde de régulation Cuve ou Pompe](images/brewtools-panel-regulation-dialog.png)

*Menu de la version 0.2.2, avec des données simulées.*

1. Cliquez sur **CUVE** ou **POMPE**, au-dessus de la grande température.
2. Dans **Sonde de régulation**, choisissez **Cuve (Tank)** ou **Pompe (Pump)**.
3. Attendez la confirmation du B150 : le panneau affiche ensuite la sonde réellement remontée par le Cloud.

Le choix est transmis au B150. En régulation **Auto** ou **Empâtage**, son régulateur utilise cette température comme entrée pour la consigne. En régulation **Manuel**, la chauffe reste réglée en pourcentage. La sélection seule n’envoie pas de commande de consigne, de marche de chauffe ou de marche de pompe.

La nouvelle entité Home Assistant **Sonde de régulation** permet également ce choix depuis la page de l’appareil. Ses options sont `tank` et `pump`. Choisir la sonde déjà active ne renvoie aucune commande. Une source inconnue ou des données contradictoires rendent ce contrôle indisponible.

Avec `primary_sensor: auto`, la grande température suit la sonde de régulation. Les valeurs `primary_sensor: tank` et `primary_sensor: pump` fixent seulement la température affichée ; si elle diffère de la sonde de régulation, le panneau l’indique explicitement. La carte n’envoie aucune sélection automatiquement au chargement, au redémarrage ou lors de l’enregistrement de cette préférence.

Exemples avec données simulées : [régulation sur Pompe](images/brewtools-panel-regulation-pump.png) et [température de cuve affichée avec régulation sur Pompe](images/brewtools-panel-regulation-display-override.png).

Le fonctionnement du régulateur est décrit dans le [manuel Brewtools, section Heater control](https://docs.brewtools.com/brewing/pro-series-brewing-system/control-system#heater-control).

## Boutons latéraux et minuterie

- **Flocon / affichage auxiliaire :** fait défiler localement la minuterie, la température de retour et la température d’empâtage.
- **Engrenages :** ouvre les températures et les informations d’état de l’appareil. Cet écran sert à consulter les données ; il ne modifie pas les calibrations du B150.
- **Maison :** revient à l’affichage principal de la carte. Cette navigation reste dans Home Assistant.

La **minuterie est en lecture seule**. Elle affiche la valeur transmise par la cuve et se met à jour avec les données du Cloud. Aucun décompte local n’est ajouté entre deux actualisations ; le réglage, le démarrage et la pause de la minuterie restent à effectuer sur l’appareil.

Le panneau ne propose pas de démarrage de recette ou de départ différé.

## Options de la carte

Les options courantes se règlent dans l’éditeur visuel ou dans le YAML de la carte. La correspondance avancée `entities` se configure uniquement en YAML.

| Option | Valeur par défaut | Utilisation |
| --- | --- | --- |
| `type` | Obligatoire | Toujours `custom:brewtools-panel-card`. |
| `device_id` | Détection automatique | Identifiant de l’appareil **dans Home Assistant**, à préciser lorsqu’il existe plusieurs B150. Utilisez le sélecteur de l’éditeur pour le renseigner. |
| `name` | `B150 PRO` | Nom facultatif utilisé dans le bandeau d’état. |
| `show_status` | `true` | Affiche le bandeau d’état ; `false` le masque. |
| `primary_sensor` | `auto` | `auto` suit la sonde active de régulation ; `tank` affiche la cuve ; `pump` affiche la pompe. |
| `entities` | Aucune correspondance manuelle | Option avancée : correspondance entre rôles et identifiants d’entités du B150 sélectionné. La détection automatique suffit dans l’usage courant. |

`primary_sensor` modifie uniquement **la température présentée par la carte**. Ce choix ne change pas la sonde utilisée par le régulateur du B150.

En mode `auto`, une sonde active non renseignée s’affiche comme inconnue ; la carte ne choisit pas arbitrairement la température de la cuve.

Exemple avec un nom personnalisé :

```yaml
type: custom:brewtools-panel-card
name: B150 du local
show_status: true
primary_sensor: auto
```

Pour plusieurs B150, le champ `device_id` doit contenir l’identifiant Home Assistant de l’appareil choisi. Ce n’est ni le nom de la cuve, ni le numéro présent dans son URL Brewtools Cloud.

## Retour des commandes

Les boutons et curseurs utilisent les entités de l’intégration. Celle-ci recharge l’état avant une commande, vérifie les conditions de contrôle, envoie la commande une seule fois et attend une nouvelle télémétrie confirmant le résultat.

Si la confirmation manque, Home Assistant signale un résultat incertain et actualise l’état. La commande peut avoir été appliquée ; vérifiez la cuve et les valeurs remontées avant de la relancer. Le comportement complet est décrit dans le [README](../README.md#disponibilité-et-confirmation-des-commandes).

## Dépannage

### « Custom element doesn’t exist: brewtools-panel-card »

1. Vérifiez que **Brewtools Cloud 0.2.2** est installé et qu’une entrée est configurée dans **Paramètres → Appareils et services**. Le téléchargement depuis HACS seul n’active pas l’intégration.
2. Redémarrez Home Assistant, puis rechargez complètement la page (**Ctrl + F5** sur un ordinateur Windows).
3. Dans **Paramètres → Tableaux de bord → ⋮ → Ressources**, vérifiez la présence de cette ressource. Si elle manque, ajoutez-la ; si une ancienne version est présente, modifiez son URL :

   - URL : `/brewtools_cloud/brewtools-panel-card.js?v=0.2.2`
   - Type : **Module JavaScript**

4. Actualisez le tableau de bord. Son YAML reste `type: custom:brewtools-panel-card`.

Si l’URL du fichier, ouverte sur votre adresse Home Assistant, renvoie **404**, vérifiez le chargement de l’intégration et la présence du dossier `frontend` complet. Si les ressources sont gérées en YAML, utilisez la section correspondante ci-dessus.

L’enregistrement des ressources et le type `module` suivent la [documentation Home Assistant](https://contributors.home-assistant.io/frontend/custom-ui/resources/).

### Autres symptômes

| Symptôme | Action |
| --- | --- |
| La carte Brewtools n’apparaît pas dans la liste | Vérifier la version de l’intégration, redémarrer Home Assistant, puis actualiser le navigateur. |
| Message « Custom element doesn’t exist: brewtools-panel-card » | Appliquer les étapes de diagnostic ci-dessus, notamment la ressource JavaScript et la version installée. |
| Plusieurs appareils sont disponibles | Choisir le B150 dans l’éditeur de la carte afin de renseigner son `device_id`. |
| Des valeurs manquent | Vérifier les entités de l’appareil, la présence des sondes et la dernière réception de données. |
| Les commandes sont indisponibles | Vérifier l’option de commande de l’intégration, l’autorisation distante du B150, son écran manuel et la fraîcheur des données. |
| Le curseur de chauffe ne se règle pas | Sélectionner la régulation **Manuel** pour régler directement le pourcentage de chauffe. |
| Le choix Cuve/Pompe est indisponible | Vérifier la version 0.2.2, l’entité Sonde de régulation, les conditions de commande et la cohérence des données reçues. |
| La consigne disparaît en régulation Manuel | Comportement prévu : la chauffe se règle alors en pourcentage. |
| La minuterie ne décompte pas chaque seconde | Elle affiche les valeurs reçues du Cloud, à la fréquence de lecture de l’intégration. |

## Référence visuelle et typographie

Le panneau reprend les codes visuels de l’écran Pro et de la référence fournie pour ce projet. Les valeurs et commandes sont rendues par la carte et reliées aux entités Home Assistant ; le tableau de bord n’utilise pas une photographie de l’écran comme fond.

La typographie **Teko** est distribuée sous **SIL Open Font License 1.1**. Sa [licence](../custom_components/brewtools_cloud/frontend/assets/OFL.txt) accompagne les fichiers de police livrés avec l’intégration. Ce choix reproduit l’esprit condensé de l’affichage ; il n’identifie pas la police originale du firmware Brewtools.

Références : [contrôle BTOS Pro](https://docs.brewtools.com/brewing/pro-series-brewing-system/control-system), [police Teko et sa licence](https://github.com/google/fonts/tree/main/ofl/teko).
