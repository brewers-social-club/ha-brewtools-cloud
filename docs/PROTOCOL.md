# Protocole Brewtools Cloud observé

## Périmètre et niveau de validation

Ce document décrit l’interface utilisée par la version **0.2.3** de l’intégration. Les observations datent du **4 décembre 2026** et concernent le tableau de bord d’un **B150 Pro, firmware V2.2.1**.

Il s’agit du protocole interne de l’application web Brewtools Cloud, avec une session Laravel et des composants Livewire. **Ce document n’est pas une spécification publiée par Brewtools.** La prise en charge est volontairement limitée aux éléments observés dans cette interface.

Les routes de lecture, la structure des pages et les liaisons de commandes de l’interface ont été examinées. Les requêtes d’écriture et leurs erreurs ont été vérifiées par des tests simulés. Aucune commande physique de chauffe ou de pompe n’a été effectuée pendant le développement ; la chaîne complète depuis l’instance Home Assistant de l’utilisateur reste à valider. Voir [le bilan de validation](../VALIDATION.md).

## Architecture de l’intégration

| Fichier | Responsabilité |
| --- | --- |
| `session.py` | Session HTTP isolée, connexion, cookies, CSRF, erreurs HTTP et refus des redirections. |
| `api.py` | Découverte, extraction des snapshots, méthodes de commande autorisées et confirmation de la télémétrie. |
| `models.py` | Appareil, état, unité et conditions de fraîcheur/commande. |
| `coordinator.py` | Lecture mutualisée, sérialisation des appels, publication des états confirmés et remontée des erreurs dans HA. |
| `entity.py` et plateformes | Entités HA et contrôles de disponibilité/valeur. |
| `config_flow.py` | Connexion dans l’interface HA, choix du système, réauthentification et options. |
| `diagnostics.py` | Export limité à une liste de renseignements techniques non sensibles. |

L’intégration utilise des lectures HTTP périodiques. L’application web comporte aussi un transport temps réel Laravel Echo/Reverb, mais cette intégration ne s’abonne pas à ses canaux WebSocket.

## Origine et routes

L’origine autorisée est **`https://brewtools.cloud`**, en HTTPS, sans identifiants intégrés à l’URL. Les redirections ne sont pas suivies automatiquement.

| Méthode | Route | Usage |
| --- | --- | --- |
| `GET` | `/login` | Établir la session et obtenir le jeton CSRF de connexion. |
| `POST` | `/login` | Authentification email/mot de passe. |
| `GET` | `/systems` | Découvrir les systèmes liés au compte authentifié. |
| `GET` | `/systems/{id}` | Lire le tableau de bord et son snapshot signé. |
| `POST` | `/devices/{id}/live-mode/ping` | Signal de présence du mode d’affichage live. |
| `POST` | `/livewire/update` | Appeler une des méthodes de commande explicitement autorisées. |

`{id}` est un identifiant obtenu depuis la liste des systèmes. Les liens avec suffixe descriptif de forme `/systems/{id}-{nom}` sont reconnus, puis l’accès utilise la route canonique `/systems/{id}`. Le code vérifie que l’identifiant de la page, celui du snapshot et le système sélectionné correspondent.

Le `ping` live a été observé à une cadence de 20 secondes dans l’application web. L’intégration l’envoie à l’occasion de ses lectures, au maximum une fois toutes les 20 secondes ; un intervalle de lecture supérieur l’espace davantage. Cette requête ne contient aucune consigne de chauffe ou de pompe et ne remplace pas l’autorisation distante propre au B150.

## Authentification et expiration

1. `GET /login` fournit une balise `meta[name="csrf-token"]` et les cookies de session.
2. `POST /login` transmet un objet JSON avec `email`, `password` et `remember: "on"`, conformément au formulaire observé.
3. Le jeton est envoyé dans `X-CSRF-TOKEN`. Les en-têtes `X-Requested-With`, `Origin` et `Referer` suivent le fonctionnement du formulaire.
4. Le frontend attend une liste de rôles. Les rôles reconnus observés incluent `Customer`, `Brewtools Crew`, `Brewtools Crew Admin` et `Super Admin`.
5. Les lectures authentifiées utilisent les cookies de cette session isolée.

Un seul nouvel essai du **POST de connexion** est possible si le serveur le refuse avec HTTP 419 : le client relit d’abord le CSRF. Une lecture constatant l’expiration de la session peut provoquer une reconnexion contrôlée avant d’être reprise.

Ces mécanismes ne s’appliquent pas au renvoi d’une commande matérielle : **une écriture Livewire n’est jamais répétée automatiquement**, y compris après un problème de session ou un délai dépassé. Une réauthentification demandée à l’utilisateur ne relance pas son action précédente.

Le mot de passe ne figure pas dans les logs ni dans les diagnostics. Il est conservé par le mécanisme de configuration standard de Home Assistant pour les connexions suivantes. Cookies et documents signés sont des éléments privés de transport.

## Snapshot de tableau de bord

Le tableau de bord étudié contient un composant Livewire dont le nom est :

```text
devices.brewing-dashboard
```

L’attribut HTML `wire:snapshot` contient une chaîne JSON signée. Le client conserve **cette chaîne exacte** pour l’écriture : il ne modifie ni son `checksum`, ni les données incluses, ni l’identité du composant.

Pour la lecture seulement, le JSON est décodé. Les formes Livewire synthétisées `arr`, `cbn` et `mdl` observées sont déballées avec une profondeur bornée. Les valeurs de `deviceSnapshot`, lorsqu’elles existent, sont complétées par les propriétés du composant principal.

L’extraction refuse notamment :

- un composant absent ou ambigu ;
- un appareil différent de celui sélectionné ;
- un chemin de composant incompatible ;
- un snapshot dépourvu de signature ;
- un jeton CSRF inexploitable ;
- une route de mise à jour autre que celle observée.

Le parseur ne transforme pas un nouvel appareil ou un nouveau format en compatibilité supposée.

## Champs de télémétrie utilisés

| Champ Cloud | Interprétation retenue | Traitement |
| --- | --- | --- |
| `temperatureUnit` | Unité de l’appareil | Seul `0 = °C` est pris en charge. |
| `temperatureTank` | Température de cuve | Chaîne ou nombre fini. |
| `temperaturePump` | Température de pompe | Chaîne ou nombre fini. |
| `temperatureReturn` | Température de retour | Chaîne ou nombre fini. |
| `temperatureMash` | Sonde d’empâtage | La valeur `0` observée avec « aucune sonde » devient inconnue. |
| `temperatureSetpoint` | Consigne remontée | Prioritaire sur le champ éditable `targetTemperature`. |
| `targetTemperature` | Valeur de consigne dans le formulaire | Repli uniquement si `temperatureSetpoint` est absent. |
| `heaterState` | État de la chauffe | Booléen ou entier `0`/`1`. |
| `pumpState` | État de la pompe | Booléen ou entier `0`/`1`. |
| `heaterPercentage` | Réglage de pourcentage de chauffe | Peut rester non nul lorsque la chauffe est arrêtée. |
| `pumpPercentage` | Réglage de pourcentage de pompe | Ne représente pas un débit mesuré. |
| `heaterControlMode` | Régulation de chauffe | `0` Auto, `1` Empâtage, `2` Manuel. |
| `currentWindow` | Écran/mode global de fonctionnement | `2` correspond au fonctionnement manuel observé. |
| `currentState` | Libellé de fonctionnement | Affiché comme texte remonté par le Cloud. |
| `isDeviceOffline` | État hors ligne signalé par le Cloud | Doit être explicitement faux pour autoriser une télémétrie actuelle. |
| `isRemoteControlActivated` | Autorisation de commande distante | Doit être explicitement vraie pour commander. |
| `lastDataReceivedAt` | Horodatage de télémétrie | Date avec fuseau obligatoire. |
| `firmwarePackageVersion` | Version du firmware | Diagnostic et information de l’appareil. |
| `recipeName` | Recette courante | Valeur absente ou vide : inconnue ; entité désactivée par défaut. |
| `timerIsRunning` | Minuterie en cours | Booléen ou entier `0`/`1`. |

`timerTimeMinutes` et `timerTimeSeconds` alimentent la minuterie en lecture seule. `currentStageText` n’est pas exposé comme commande.

### Sonde de régulation

La source est lue dans les cellules `wire:key="temp-card-tank"` et `wire:key="temp-card-pump"` : le libellé de la sonde active porte les classes `fcs-label fcs-pill`. La lecture exige une seule source active.

`activeTemperatureSensor` est présent dans les propriétés du composant et dans `deviceSnapshot`. Ces deux valeurs sont relevées séparément avant toute fusion : elles doivent être des entiers non booléens identiques pour corroborer la source lue dans le DOM. Le cas Tank avec la valeur `0` a été observé. Aucune valeur numérique n’est attribuée arbitrairement à Pump et aucune valeur d’enum n’est envoyée par la commande.

La cellule Tank porte `wire:click="onTankCardClick"` et la cellule Pump porte `wire:click="onPumpCardClick"`, sans paramètres. L’interface indique « Click to change sensor » pour la cellule inactive et propose l’édition de consigne sur la cellule active. Pour cette raison, une demande portant sur la source déjà active est traitée sans POST.

Les valeurs manquantes, non numériques ou non finies ne deviennent jamais zéro par défaut. Le réglage de pourcentage ne doit pas être converti en consommation électrique mesurée.

## Conditions de commande

Une commande doit satisfaire simultanément les conditions suivantes :

| Condition | Règle de la version 0.2.3 |
| --- | --- |
| Option HA | `enable_control` activée ; valeur initiale vraie. |
| Lecture Cloud | Dernière mise à jour réussie. |
| Appareil en ligne | `isDeviceOffline` explicitement faux. |
| Fraîcheur | Âge de télémétrie compris entre −30 et +180 secondes. |
| Autorisation distante | `isRemoteControlActivated` explicitement vraie. |
| Fonctionnement | `currentWindow == 2`. |
| Réglage de chauffe en % | En plus, `heaterControlMode == 2`. |
| Consigne de température | En plus, unité Celsius reconnue. |
| Sélection de sonde | En plus, source actuelle identifiée dans le DOM et corroborée par les deux champs de télémétrie. |

Ces règles existent dans les entités et sont recontrôlées à partir d’un état relu immédiatement avant l’écriture. L’intégration ne commande pas l’activation ou la prolongation de l’autorisation distante et ne restaure aucune sortie après un redémarrage.

La lecture du DOM authentifié et de l’inventaire des champs du snapshot confirme seulement `isRemoteControlActivated` pour l’autorisation distante. Aucune échéance, durée restante ni action de renouvellement n’a été identifiée dans cette interface. La limite de 48 heures rapportée sur le B150 ne permet donc pas de déduire une échéance depuis le démarrage de Home Assistant. `lastDataReceivedAt` et les champs de minuterie de brassage ne décrivent pas cette session. Le [guide d’autorisation](REMOTE_CONTROL.md) propose une notification optionnelle sur l’état réel du capteur binaire.

## Méthodes de commande observées

La liste des commandes est fermée : aucun nom de méthode arbitraire ne peut être envoyé depuis une action Home Assistant.

| Commande interne | Méthode Livewire | Paramètres | Bornes |
| --- | --- | --- | --- |
| `heater_enabled` | `setHeaterState` | `[true]` ou `[false]` | Booléen. |
| `pump_enabled` | `setPumpState` | `[true]` ou `[false]` | Booléen. |
| `heater_percentage` | `setHeaterPercentage` | Pourcentage sous forme de chaîne, par exemple `["40"]` | Entier de 0 à 100. |
| `pump_percentage` | `setPumpPercentage` | Pourcentage sous forme de chaîne, par exemple `["50"]` | Entier de 0 à 100. |
| `heater_mode` | `setHeaterControlMode` | `[0]`, `[1]` ou `[2]` | Auto, Empâtage, Manuel. |
| `target_temperature` | `saveSetting` | `["temperatureSetpoint", "65.0"]` | 10 à 90 °C, pas de 0,1. |
| `active_temperature_sensor` = `tank` | `onTankCardClick` | `[]` | Source connue ; aucun envoi si déjà Tank. |
| `active_temperature_sensor` = `pump` | `onPumpCardClick` | `[]` | Source connue ; aucun envoi si déjà Pump. |

L’enveloppe suit le client Livewire de la page. Exemple de structure avec données fictives :

```json
{
  "_token": "<CSRF_PRIVE_DE_LA_PAGE>",
  "components": [
    {
      "snapshot": "<CHAINE_SIGNEE_EXACTEMENT_RECUE>",
      "updates": {},
      "calls": [
        {
          "path": "",
          "method": "saveSetting",
          "params": ["temperatureSetpoint", "65.0"]
        }
      ]
    }
  ]
}
```

Le POST utilise le type JSON, le CSRF de la page et l’en-tête `X-Livewire`. Le snapshot constitue une donnée signée, pas un modèle à reconstruire ou à éditer. Les paramètres et noms de méthodes ci-dessus viennent de l’interface observée ; leur application physique n’a pas été testée pendant ce développement.

## Confirmation, erreurs et absence de répétition

1. Les lectures et commandes de l’entrée HA sont sérialisées.
2. L’état et le snapshot sont relus avant l’action.
3. Si la valeur demandée est déjà confirmée dans cet état, aucune écriture supplémentaire n’est envoyée.
4. Sinon, le client transmet une seule commande.
5. La réponse doit être un résultat Livewire du même composant, sans erreur de validation, redirection ou événement `command-error`/`command-timeout`.
6. Après cette réponse, le client recherche pendant au plus 12 secondes un nouvel état de l’appareil. Les lectures de confirmation sont espacées d’environ 1,5 seconde.
7. La confirmation exige un appareil encore en ligne, une valeur conforme et un `lastDataReceivedAt` strictement plus récent que celui lu avant l’action.

Un HTTP 200 ou la simple modification du snapshot de réponse ne suffit donc pas à valider le matériel. L’état HA n’est publié comme réussi qu’après cette confirmation. Une incertitude remonte à Home Assistant et provoque une nouvelle lecture, **sans renvoyer la commande**.

Pour un changement de sonde réellement envoyé, la confirmation exige en plus que la source DOM corresponde au choix demandé, que les deux entiers de sonde soient corroborés et que cet identifiant diffère de celui relevé avant l’envoi. Une pastille cible accompagnée d’anciens identifiants ne suffit pas, même si une autre télémétrie fait avancer l’horodatage.

### Attente de l’affichage dans le panneau

Le service d’entité attend la confirmation du client, puis le coordinateur publie l’état vérifié. La réponse du service et les mises à jour reçues par la carte peuvent néanmoins être traitées dans un ordre différent. Le panneau conserve donc son masque de chargement jusqu’au succès du service **et** au rendu d’un retour conforme. Pour une modification réelle, une progression de la dernière réception est également attendue lorsque cet horodatage est disponible.

Cette attente d’interface est bornée et ne constitue pas un nouvel envoi. Un délai dépassé est présenté comme une confirmation manquante, jamais comme un succès. Si le service reste en cours après la borne d’interface, de nouvelles commandes restent bloquées jusqu’à sa fin. Les erreurs ne provoquent aucun renvoi automatique.

Un délai dépassé peut laisser une commande appliquée mais non confirmée. L’intégration ne promet pas d’annuler une telle commande : elle indique l’incertitude pour permettre à l’utilisateur de vérifier l’état réel.

## Lecture périodique et disponibilité

L’intervalle configuré vaut 20 secondes par défaut, avec des bornes de 10 à 120 secondes. Les entités partagent un même coordinateur. Un HTTP 429 peut temporairement allonger cet intervalle selon `Retry-After`, avec une attente bornée à une heure ; un succès rétablit la fréquence configurée.

Lorsque l’appareil devient hors ligne ou que sa télémétrie périme, les mesures courantes et commandes sont indisponibles. Les diagnostics `online`, `last_seen` et `firmware` peuvent rester disponibles si le Cloud répond, car ils permettent de distinguer un appareil hors ligne d’un service Cloud inaccessible.

## Confidentialité et fixtures de tests

Les fixtures contiennent des identifiants et jetons fictifs. Aucun identifiant personnel du compte étudié, cookie authentifié, mot de passe ou snapshot signé réel ne doit être ajouté au projet.

Le diagnostic HA exporte uniquement la version de l’intégration, l’état de mise à jour, l’option de commande, l’intervalle de lecture, quelques indicateurs de fonctionnement, l’unité, le firmware et les noms de champs reconnus présents. Il n’exporte pas les identifiants d’appareil ou de compte, les URLs privées, les recettes, les cookies, le CSRF ou le snapshot.

## Sources primaires et observations

- [Changelog officiel Brewtools Pro](https://docs.brewtools.com/brewing/pro-series-brewing-system/control-system/changelog) : annonce des fonctions Cloud de contrôle manuel, recette et départ différé, ainsi que l’affichage du temps restant d’une session distante.
- [Documentation officielle du contrôleur Pro](https://docs.brewtools.com/brewing/pro-series-brewing-system/control-system) : fonctions de la cuve, modes de chauffe et commande de pompe.
- [Page de connexion Brewtools Cloud](https://brewtools.cloud/login) : formulaire, CSRF et format de connexion publics.
- [Client Livewire servi par Brewtools Cloud](https://brewtools.cloud/vendor/livewire/livewire.js) : format des messages et traitement des réponses par l’application web ; le fichier servi peut évoluer.
- Pages authentifiées `/systems` et `/systems/{id}` du propriétaire : composant, champs, liaisons de commandes et maintien du mode live, examinés le 4 décembre 2026. Aucune copie authentifiée brute n’est distribuée.
- [Home Assistant : récupération des données et coordinateurs](https://developers.home-assistant.io/docs/integration_fetching_data/) et [contrat des entités](https://developers.home-assistant.io/docs/core/entity/) : architecture des entités et du cycle de mise à jour.

Les sources publiques décrivent les capacités générales et l’infrastructure. Les noms de champs et méthodes spécifiques au B150 reposent sur l’interface authentifiée observée, puis sur des tests simulés ; ils ne sont pas présentés comme une garantie de stabilité du fabricant.
