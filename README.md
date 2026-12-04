# Brewtools Cloud pour Home Assistant

[![Version](https://img.shields.io/github/v/release/brewers-social-club/ha-brewtools-cloud)](https://github.com/brewers-social-club/ha-brewtools-cloud/releases)
[![Tests](https://github.com/brewers-social-club/ha-brewtools-cloud/actions/workflows/tests.yml/badge.svg)](https://github.com/brewers-social-club/ha-brewtools-cloud/actions/workflows/tests.yml)
[![Licence MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Version 0.2.3 — intégration communautaire expérimentale pour le Brewtools B150 Pro.**

Projet open source de [Brewers Social Club](https://github.com/brewers-social-club), sous [licence MIT](LICENSE).

Cette intégration ajoute dans Home Assistant les températures, l’état de la cuve et les commandes de chauffe et de pompe accessibles depuis Brewtools Cloud. La configuration se fait dans l’interface de Home Assistant, avec le compte Brewtools Cloud et le choix de l’appareil.

Elle repose sur l’interface web interne de [Brewtools Cloud](https://brewtools.cloud), observée le **4 décembre 2026 sur un B150 Pro équipé du firmware V2.2.1**. Cette interface n’est pas une API publique documentée : une modification du site Brewtools peut nécessiter une mise à jour de l’intégration.

Le parcours complet de configuration et les entités sont testés avec **Home Assistant 2026.10.4**. Le client et les entités sont également vérifiés avec **Home Assistant 2026.12.0**. La lecture de la page réelle et les formats de commandes ont été étudiés ; **aucune commande physique n’a été exécutée pendant le développement**. L’utilisateur a confirmé le fonctionnement du panneau après la version 0.2.1 ; les nouvelles commandes de sélection de sonde restent à valider de bout en bout sur son installation. Le détail des vérifications figure dans [VALIDATION.md](VALIDATION.md).

## Installation rapide avec HACS ou Marketplace

**Version minimale déclarée : Home Assistant 2026.10.4.** Ajoutez ce projet comme **dépôt personnalisé** : il n’est pas référencé dans le catalogue par défaut.

[![Ouvrir le dépôt dans Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=brewers-social-club&repository=ha-brewtools-cloud&category=integration)

Le bouton ouvre le dépôt dans votre instance et vous permet de confirmer son ajout, puis son installation. Il ne configure pas votre compte Brewtools à votre place.

- **Home Assistant 2026.11 et versions suivantes :** ouvrez **Paramètres → Marketplace**. Le Marketplace est intégré à Home Assistant et accepte également le bouton HACS ci-dessus.
- **Home Assistant 2026.10.4 :** utilisez votre installation de **HACS**.

Si vous préférez saisir le dépôt manuellement :

| Interface | Parcours |
| --- | --- |
| Marketplace | **Ajouter à partir d’un lien** (*Add from link*), puis collez l’URL ci-dessous et confirmez. Connectez GitHub si demandé pour ce dépôt personnalisé. |
| HACS | Menu **⋮ → Dépôts personnalisés**, collez l’URL ci-dessous, choisissez le type **Intégration**, puis ajoutez-le. |

```text
https://github.com/brewers-social-club/ha-brewtools-cloud
```

Ouvrez ensuite **Brewtools Cloud** dans la liste et choisissez **Télécharger / Installer**. Avec HACS, redémarrez Home Assistant après le téléchargement ; avec Marketplace, suivez l’éventuelle demande de redémarrage. Poursuivez avec [l’ajout du compte et du B150](#3-ajouter-le-compte-et-le-b150).

Références : [liens My Home Assistant pour HACS](https://hacs.xyz/docs/use/my/) et [dépôts personnalisés du Marketplace](https://www.home-assistant.io/integrations/marketplace/#custom-repositories).

## Installation manuelle

### 1. Copier l’intégration

Téléchargez l’archive de la [version souhaitée sur GitHub](https://github.com/brewers-social-club/ha-brewtools-cloud/releases), décompressez-la, puis copiez le dossier complet :

```text
custom_components/brewtools_cloud
```

dans le répertoire de configuration de Home Assistant. Le résultat doit être :

```text
/config/custom_components/brewtools_cloud/manifest.json
```

Conservez toute l’arborescence : les fichiers Python et les dossiers `frontend`, `translations` et `brand` doivent se trouver à côté de `manifest.json`. Copiez **tout le dossier `frontend`**, y compris ses sous-dossiers, pour installer la carte de pilotage et sa police. Utilisez votre accès habituel aux fichiers Home Assistant : partage réseau, Studio Code Server ou SSH. Avec Home Assistant Container, `/config` désigne le dossier de configuration monté dans le conteneur.

Il n’y a pas d’application complémentaire à installer, de broker MQTT à configurer ni de bloc YAML à ajouter.

### 2. Redémarrer Home Assistant

Redémarrez Home Assistant après la copie. Si l’intégration n’apparaît pas ensuite dans la recherche, actualisez également la page du navigateur.

### 3. Ajouter le compte et le B150

Dans **Paramètres → Appareils et services → Ajouter une intégration**, recherchez **Brewtools Cloud**.

1. Renseignez l’adresse email et le mot de passe utilisés sur Brewtools Cloud.
2. Sélectionnez votre B150 dans la liste des appareils du compte.
3. Terminez la configuration : les entités sont créées sous un même appareil.

Le B150 doit déjà être associé à ce compte. Une entrée d’intégration correspond à un appareil ; répétez l’ajout pour un autre système compatible. Le projet refuse d’ajouter deux fois le même appareil.

Les autres appareils Brewtools, notamment les systèmes FCS, ne sont pas déclarés compatibles par cette version.

## Tableau de bord de pilotage

La version **0.2.0** inclut une carte de pilotage **entièrement en français**, inspirée du style de l’écran physique du B150 : fond sombre, grandes températures, commandes bleues, voyants verts et curseurs de chauffe et de pompe. Elle est consacrée au **fonctionnement manuel** de la cuve.

![Panneau de pilotage Brewtools en français](docs/images/brewtools-panel-desktop.png)

*Capture du rendu réel de la carte, avec des données simulées.*

La version **0.2.1** corrige l’enregistrement de la carte pour éviter l’erreur « Custom element doesn’t exist: brewtools-panel-card ». Après la mise à jour, **redémarrez Home Assistant et actualisez complètement le navigateur**. Une fois l’intégration configurée, elle ajoute la carte aux ressources Lovelace gérées dans l’interface. Si vos ressources sont gérées en YAML, suivez le [réglage manuel de la ressource](docs/DASHBOARD.md#ressources-gérées-en-yaml).

Ajoutez la carte depuis l’éditeur de votre tableau de bord ou avec cette configuration :

```yaml
type: custom:brewtools-panel-card
```

Lorsqu’un seul B150 est configuré, la carte retrouve ses entités automatiquement, même si leurs noms ont été personnalisés. Pour plusieurs appareils, sélectionnez celui à afficher dans l’éditeur de la carte.

Le [guide du tableau de bord](docs/DASHBOARD.md) décrit les commandes, les options et l’installation. Une [vue complète prête à copier](dashboards/brewtools.yaml) affiche le panneau sur toute la largeur. Pour essayer l’interface, téléchargez la [démo autonome](docs/preview/brewtools-panel-demo.html), puis ouvrez le fichier HTML dans votre navigateur : toutes ses données et commandes sont simulées.

Depuis la version **0.2.2**, cliquez sur le libellé **CUVE / POMPE** au-dessus de la grande température pour choisir la **sonde de régulation** : **Cuve (Tank)** ou **Pompe (Pump)**. Ce choix est transmis au B150 pour la température comparée à sa consigne en régulation Auto ou Empâtage. L’état affiché suit le retour de l’appareil. L’option de carte `primary_sensor` reste une préférence d’affichage indépendante.

Depuis la version **0.2.3**, un indicateur de chargement au centre du panneau bloque ses interactions pendant une commande. Il attend le succès du service et l’affichage du retour confirmé avant de disparaître. Les données se mettent à jour dans Home Assistant ; aucun rechargement complet du navigateur n’est nécessaire. Une attente trop longue ou une erreur est signalée sans répéter la commande.

Le [guide de l’autorisation distante](docs/REMOTE_CONTROL.md) explique le renouvellement sur le B150 et propose une automatisation optionnelle pour afficher une notification Home Assistant lorsque l’autorisation est désactivée. Le Cloud observé ne fournit pas d’échéance exploitable ni de méthode vérifiée de prolongation distante.

## Première utilisation

Ouvrez l’appareil correspondant à votre B150 dans l’intégration **Brewtools Cloud** de Home Assistant et vérifiez les températures et la dernière réception de données.

Pour utiliser les commandes, l’autorisation de contrôle distant doit être active sur le B150 et la cuve doit se trouver dans son **écran de fonctionnement manuel**. L’intégration respecte cette autorisation : elle n’envoie aucune commande destinée à l’activer.

Les commandes sont activées par défaut dans les options de l’intégration. Elles restent néanmoins indisponibles tant que les conditions ci-dessus ne sont pas remplies ou que les données de l’appareil sont trop anciennes. Pour conserver uniquement la surveillance, désactivez **Activer les commandes Home Assistant** dans les options.

Le premier essai de commande doit se faire en présence de la cuve, avec son état visible. Un redémarrage de Home Assistant ne réactive pas la chauffe ou la pompe et ne rétablit pas leurs anciennes valeurs.

## Les 23 entités

Les identifiants complets d’entité sont attribués par Home Assistant selon le nom de l’appareil, la langue et les éventuels renommages. Les clés ci-dessous identifient les fonctions ; ce ne sont pas des identifiants d’entité à recopier dans une automatisation.

### 11 capteurs

| Clé | Information | Particularité |
| --- | --- | --- |
| `tank_temperature` | Température de cuve | °C, si l’unité de l’appareil est reconnue. |
| `pump_temperature` | Température de pompe | °C. |
| `return_temperature` | Température de retour | °C. |
| `mash_temperature` | Température d’empâtage | La valeur `0` signalant l’absence de sonde devient « inconnue ». |
| `target_temperature` | Consigne de température | Reste lisible lorsque les commandes sont désactivées. |
| `heater_percentage` | Pourcentage de chauffe réglé | Réglage en %, pas une mesure de puissance électrique. |
| `pump_percentage` | Pourcentage de pompe réglé | Réglage en %, pas une mesure de débit. |
| `operating_state` | État de fonctionnement | Texte remonté par Brewtools Cloud. |
| `firmware` | Version du firmware | Entité de diagnostic. |
| `last_seen` | Dernière réception de données | Horodatage remonté par le Cloud ; entité de diagnostic. |
| `recipe` | Nom de recette | Désactivée par défaut ; à activer dans les paramètres de l’entité si nécessaire. |

Un réglage de chauffe à **29 % peut rester affiché alors que la chauffe est arrêtée**. Pour savoir si elle est active, utilisez `heater_active`. Cette version ne fournit aucune mesure en watts ou en kilowattheures et n’alimente pas directement le tableau de bord Énergie.

### 5 capteurs binaires

| Clé | Information |
| --- | --- |
| `online` | Appareil en ligne avec une télémétrie suffisamment récente. |
| `remote_control_enabled` | Autorisation de commande distante signalée par le B150. |
| `heater_active` | État actif/inactif de la chauffe. |
| `pump_active` | État actif/inactif de la pompe. |
| `timer_running` | Minuterie en cours. |

`online`, `remote_control_enabled`, `firmware` et `last_seen` sont classés comme diagnostics. **Seule l’entité `recipe` est désactivée par défaut** ; le classement « diagnostic » ne désactive pas les autres.

### 7 commandes

| Type | Clé | Valeurs acceptées |
| --- | --- | --- |
| Interrupteur | `heater` | Marche/arrêt de la chauffe. |
| Interrupteur | `pump` | Marche/arrêt de la pompe. |
| Nombre | `target_temperature` | De 10 à 90 °C, par pas de 0,1 °C. |
| Nombre | `heater_percentage` | De 0 à 100 %, par pas de 1 ; seulement en régulation de chauffe manuelle. |
| Nombre | `pump_percentage` | De 0 à 100 %, par pas de 1. |
| Sélection | `heater_mode` | Auto, Empâtage ou Manuel. |
| Sélection | `active_temperature_sensor` | Cuve (`tank`) ou Pompe (`pump`) comme sonde de régulation. |

Le **mode de fonctionnement manuel de la cuve** et le **mode de régulation de chauffe Manuel** sont deux réglages distincts. Le premier autorise les commandes de cette intégration. Le second permet en plus de modifier directement le pourcentage de chauffe.

Les capteurs et les nombres de consigne coexistent volontairement : les capteurs restent utilisables pour la surveillance lorsque les commandes sont indisponibles.

## Options

Ouvrez les options de l’entrée **Brewtools Cloud** dans **Paramètres → Appareils et services**.

| Option | Valeur initiale | Effet |
| --- | --- | --- |
| Activer les commandes Home Assistant | Activé | Active les interrupteurs, nombres et sélections lorsque le B150 autorise le contrôle. Désactiver cette option conserve la lecture. |
| Intervalle de lecture | 20 secondes | Réglable de 10 à 120 secondes. Un même cycle actualise toutes les entités de l’appareil. |

Les options rechargent l’intégration. Il n’y a pas de restauration automatique des sorties à ce rechargement.

La lecture dépend d’Internet et de Brewtools Cloud. La valeur de l’intervalle est une fréquence d’interrogation ; elle ne garantit pas que le Cloud ait reçu une nouvelle mesure à chaque lecture.

## Disponibilité et confirmation des commandes

Une mesure est considérée comme actuelle si le Cloud n’annonce pas l’appareil hors ligne et si son horodatage date d’au plus **180 secondes**. Un horodatage situé à plus de **30 secondes dans le futur** est refusé. Si la télémétrie est périmée, les températures et les commandes deviennent indisponibles. La dernière réception, la version de firmware et l’indication de connexion restent consultables tant que le Cloud lui-même répond.

Avant chaque commande, l’intégration recharge l’état et le document signé du Cloud, puis vérifie à nouveau les conditions de contrôle. Elle envoie la commande **une seule fois**. Après la réponse du serveur, elle attend jusqu’à **12 secondes** une nouvelle télémétrie portant un horodatage plus récent et la valeur demandée. L’affichage n’est pas changé artificiellement au moment du clic.

Si la confirmation manque, Home Assistant signale un résultat incertain et actualise l’état. La commande a éventuellement été appliquée sans que sa confirmation ait été reçue ; vérifiez la cuve et les valeurs remontées avant de la relancer manuellement. Il n’y a pas de répétition automatique de cette commande.

## Limites de la version 0.2.2

- **Celsius uniquement.** Une unité inconnue rend les températures et la consigne indisponibles ; aucune conversion de format Brewtools non vérifié n’est supposée.
- **Commandes en fonctionnement manuel uniquement.** La lecture demeure possible dans les autres modes si les champs sont présents.
- **Pas de consigne supérieure à 90 °C.** Cette borne reprend le contrôle de consigne observé ; le mode de régulation manuelle reste une fonction distincte.
- Sélection de sonde de régulation limitée à **Cuve / Pompe** ; les sondes Retour et Empâtage sont consultables.
- Pas de démarrage de recette, de départ différé, de calibration ou de mise à jour du firmware depuis cette intégration.
- Pas de fonctionnement local autonome : le transport de cette version passe par Brewtools Cloud.
- Les versions de Home Assistant antérieures à 2026.10.4 et les autres modèles Brewtools ne sont pas annoncés comme validés.

## Dépannage

| Symptôme | Vérification utile |
| --- | --- |
| L’intégration n’apparaît pas dans la recherche | Vérifier le chemin exact de `manifest.json`, redémarrer Home Assistant, puis actualiser le navigateur. |
| Authentification refusée | Tester le compte sur Brewtools Cloud et vérifier que l’adresse email est validée. |
| Aucun appareil proposé | Vérifier que le B150 est bien associé au compte saisi. |
| Appareil non pris en charge | Le tableau de bord reçu doit être celui de la série Pro observée. La version ne prend pas en charge les interfaces FCS. |
| Températures visibles, commandes indisponibles | Vérifier l’option de commande, l’autorisation distante du B150 et son écran manuel. |
| Seul le réglage de pourcentage de chauffe est indisponible | Sélectionner la régulation de chauffe Manuel si vous souhaitez contrôler ce pourcentage. |
| Températures inconnues ou indisponibles | Vérifier l’unité Celsius, les sondes et la dernière réception de télémétrie. Une sonde d’empâtage absente ne vaut pas 0 °C. |
| Résultat de commande incertain | Lire le nouvel état et vérifier l’appareil ; la commande n’a pas été renvoyée automatiquement. |
| Limitation de requêtes par le Cloud | L’intégration espace les lectures selon la réponse du serveur. Éviter les rechargements répétés. |
| Mot de passe changé ou session devenue invalide | Suivre la demande de réauthentification affichée par Home Assistant. |

Pour décrire un problème, téléchargez les **diagnostics de l’intégration** depuis Home Assistant et joignez la version du firmware, le message d’erreur et l’action concernée. Les diagnostics sont construits à partir d’une liste de champs autorisés ; ils excluent les identifiants du compte et de l’appareil, les cookies, le mot de passe, les jetons CSRF et les documents signés.

## Données de connexion

L’adresse email et le mot de passe sont stockés dans la configuration interne standard de Home Assistant (`.storage`). Ils permettent de renouveler une session Cloud expirée. Les cookies sont conservés dans la session HTTP de l’intégration pendant son fonctionnement.

N’envoyez pas les fichiers `.storage`, les pages HTML authentifiées complètes ou les captures réseau brutes pour un dépannage. Les diagnostics fournis par cette intégration sont le format prévu pour un partage.

## Mise à jour et suppression

Avec HACS ou Marketplace, installez la mise à jour proposée puis redémarrez Home Assistant. Après une installation manuelle, remplacez le dossier `custom_components/brewtools_cloud` par celui de la nouvelle version, puis redémarrez Home Assistant. Les identifiants des entités reposent sur l’identifiant stable du système, pas sur son nom affiché.

Pour supprimer l’intégration, retirez d’abord son entrée dans **Paramètres → Appareils et services**, puis supprimez le dossier si aucun autre appareil ne l’utilise. Cette suppression ne commande pas l’arrêt de la cuve : le B150 continue de fonctionner sous son propre contrôle.

## Contribuer et signaler un problème

Ouvrez une [issue sur ce dépôt](https://github.com/brewers-social-club/ha-brewtools-cloud/issues) avec la version de Home Assistant, la version du firmware, le comportement attendu et le problème rencontré. Les diagnostics de l’intégration sont prévus pour ce partage ; relisez-les avant de les joindre.

Les contributions passent par une pull request. Le [guide de contribution](CONTRIBUTING.md) explique comment lancer les tests et documenter une évolution du protocole.

## Licence

Le code est distribué sous [licence MIT](LICENSE), copyright 2026 Brewers Social Club. Vous pouvez l’utiliser, le modifier et le redistribuer en conservant la notice de licence.

## Documentation technique et sources

- [Tableau de bord de pilotage : installation et utilisation](docs/DASHBOARD.md)
- [Protocole observé et choix d’implémentation](docs/PROTOCOL.md)
- [Bilan de validation](VALIDATION.md)
- [Documentation officielle du contrôle Brewtools Pro](https://docs.brewtools.com/brewing/pro-series-brewing-system/control-system)
- [Changelog officiel Brewtools Pro](https://docs.brewtools.com/brewing/pro-series-brewing-system/control-system/changelog)
- [Documentation Home Assistant : récupération et partage des données](https://developers.home-assistant.io/docs/integration_fetching_data/)

Ce projet n’est ni édité ni maintenu par Brewtools ou par l’équipe Home Assistant.
