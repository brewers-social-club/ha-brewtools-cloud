# Validation de Brewtools Cloud 0.2.3

Date : **4 décembre 2026**.

La version 0.2.3 ajoute un chargement bloquant pendant les commandes du panneau et un blueprint optionnel de notification sur l'autorisation distante. Les **23 entités** et les méthodes de commande Cloud de la version 0.2.2 sont conservées. Aucune commande physique n'a été envoyée pendant ce travail.

## Chargement du panneau

Les tests vérifient le blocage immédiat des clics, du clavier et des doubles envois, l'accès aux éléments extérieurs par Tab, ainsi que l'attente du succès du service et du retour effectivement affiché dans les deux ordres d'arrivée. Ils couvrent une valeur cible avec une ancienne télémétrie, les changements sans rapport, une valeur déjà actuelle, l'absence de `last_seen`, le changement d'appareil et la sonde de régulation indépendante de la préférence d'affichage.

La consigne est comparée avec le même arrondi que le texte affiché, y compris les retours en Fahrenheit. Les délais de service et d'affichage sont testés avec l'horloge simulée du navigateur. Les erreurs, les résultats tardifs, une déconnexion et le retrait/réinsertion de la carte ne provoquent aucun renvoi automatique. Si le service reste en cours après le délai d'interface, le verrou des nouvelles commandes est conservé.

| Vérification | Résultat |
| --- | --- |
| Home Assistant 2026.10.4, suite complète | **211 tests et 130 sous-tests réussis**. |
| Home Assistant 2026.12.0, client, modèles, entités et frontend | **198 tests et 130 sous-tests réussis**. |
| JavaScript | **20 tests réussis**. |
| Carte dans Chrome | **22 tests réussis**. |
| Distribution | **HACS et hassfest réussis**. |

Résultats du code de cette version : [Tests](https://github.com/brewers-social-club/ha-brewtools-cloud/actions/runs/47384791210) et [Validate](https://github.com/brewers-social-club/ha-brewtools-cloud/actions/runs/47384791688). Les captures de chargement [ordinateur](docs/images/brewtools-panel-loading-desktop.png) et [mobile](docs/images/brewtools-panel-loading-mobile.png) proviennent de ce passage dans Chrome et ont été vérifiées visuellement. Les états et commandes sont simulés ; le navigateur de test n'accède à aucun service extérieur.

## Autorisation distante et notification

Une lecture du DOM authentifié du B150 V2.2.1 a confirmé uniquement le champ `isRemoteControlActivated`. L'inventaire des champs ne fournit pas d'échéance ou de durée restante de l'autorisation. Aucune action de renouvellement n'a été identifiée dans les commandes du tableau de bord inspecté. La limite de 48 heures rapportée par l'utilisateur n'est donc pas transformée en compte à rebours depuis le démarrage de Home Assistant.

Le [blueprint de notification](blueprints/automation/brewtools_remote_control.yaml) a passé **8 tests locaux sous Home Assistant 2026.12.0**, avec les véritables schémas de blueprint et d'automatisation et le véritable moteur d'automatisation. Les états, services de notification et progression de l'horloge sont simulés. Le délai de 30 secondes, les changements d'attributs seuls, l'annulation sur état inconnu ou indisponible, le démarrage, la reconnexion et la suppression de la notification au retour de l'autorisation sont couverts. Ces huit contrôles locaux sont distincts des suites CI ci-dessus.

Le rappel n'est activé qu'après import et création d'une automatisation. Il ne renouvelle aucune autorisation et n'envoie aucune commande au Brewtools. Son premier essai sur l'instance de l'utilisateur reste à effectuer après installation.

---

# Validation historique de Brewtools Cloud 0.2.2

Date : **4 décembre 2026**.

L’utilisateur a confirmé que le panneau se charge après la version 0.2.1. La version 0.2.2 ajoute le choix de sonde de régulation **Cuve / Pompe**, avec une nouvelle entité `select` : **23 entités au total**.

Les liaisons `onTankCardClick` et `onPumpCardClick`, sans paramètres, ont été relevées dans le DOM du tableau de bord authentifié du B150. Aucune commutation physique n’a été envoyée pendant ce travail. La correspondance numérique de Pump n’est pas supposée : les tests utilisent notamment une valeur synthétique distincte pour vérifier cette indépendance.

Les tests backend couvrent la corroboration de la source, la conservation de l’absence du champ supérieur, les valeurs invalides, les conditions de commande, l’absence d’envoi pour la source déjà active et la confirmation par une nouvelle télémétrie avec un identifiant de sonde réellement changé. Une pastille DOM cible avec les anciens identifiants ne suffit pas à confirmer la commande.

Les **15 scénarios navigateur** couvrent notamment l’ouverture du menu sans commande, la sélection unique, l’absence d’état optimiste, le choix actif sans nouvel envoi, les données périmées, l’écran non manuel, la déconnexion et l’indépendance du choix d’affichage `primary_sensor`. Les clics réels sur le libellé de sonde et sur la grande température ouvrent leurs menus respectifs. Les captures utilisent des données simulées.

| Vérification | Résultat |
| --- | --- |
| Home Assistant 2026.10.4, suite complète | **211 tests et 130 sous-tests réussis**. |
| Home Assistant 2026.12.0, client, modèles, entités et frontend | **198 tests et 130 sous-tests réussis**. |
| JavaScript | **20 tests réussis**. |
| Carte dans Chrome | **15 tests réussis**. |
| Distribution | **HACS et hassfest réussis**. |

Ces résultats proviennent des workflows [Tests](https://github.com/brewers-social-club/ha-brewtools-cloud/actions/runs/47379896303) et [Validate](https://github.com/brewers-social-club/ha-brewtools-cloud/actions/runs/47379896180) du code de la version 0.2.2. Les cinq [captures du panneau](docs/images/) ont été générées par ce même passage dans Chrome et vérifiées visuellement.

Les résultats complets de la version publiée sont consultables dans les workflows [Tests](https://github.com/brewers-social-club/ha-brewtools-cloud/actions/workflows/tests.yml) et [Validate](https://github.com/brewers-social-club/ha-brewtools-cloud/actions/workflows/validate.yml). Le premier essai de changement de sonde depuis Home Assistant reste à valider sur le B150.

---

# Validation historique de Brewtools Cloud 0.2.1

Date : **4 décembre 2026**.

La version 0.2.1 corrige le chargement du panneau en l’enregistrant comme ressource Lovelace `module`. La version 0.2.0 utilisait `add_extra_js_url` ; ses tests vérifiaient l’appel de cette fonction et le fonctionnement isolé de la carte, sans vérifier son enregistrement parmi les ressources du tableau de bord. Un utilisateur a signalé l’erreur « Custom element doesn’t exist: brewtools-panel-card » après cette publication.

Les vérifications du correctif portent sur la création et la mise à jour de la ressource, la conservation des ressources tierces, le mode YAML sans écriture, les fichiers servis par Home Assistant et l’absence de double enregistrement JavaScript. Les rapports des workflows [Tests](https://github.com/brewers-social-club/ha-brewtools-cloud/actions/workflows/tests.yml) et [Validate](https://github.com/brewers-social-club/ha-brewtools-cloud/actions/workflows/validate.yml) indiquent le résultat pour chaque commit publié.

Les **13 tests de chargement serveur** passent localement avec Home Assistant 2026.12.0. Ils utilisent sa collection réelle de ressources, ses événements de disponibilité et son serveur HTTP. Le test de migration recharge depuis le stockage une ressource ajoutée manuellement avec `?v=0.2.0-lovelace`, puis vérifie sa mise à jour. Le test HTTP vérifie le module, ses deux dépendances JavaScript et la police, ainsi que l’absence d’exposition du manifeste de l’intégration.

La validation automatique du chargement serveur et celle de la carte isolée ne constituent pas une observation du tableau de bord de l’utilisateur. Un retour après mise à jour sur son instance était nécessaire pour confirmer la résolution ; l’utilisateur a depuis confirmé que le panneau fonctionne. Aucun essai de commande physique n’est effectué par ces tests.

---

# Validation historique de Brewtools Cloud 0.2.0

Date : **4 décembre 2026**.

La version 0.2.0 ajoute le panneau manuel en français sans ajouter de commande Cloud ni d'entité. Les contrôles automatisés de la version publiée sont consultables dans [GitHub Actions](https://github.com/brewers-social-club/ha-brewtools-cloud/actions).

## Vérifications du panneau

| Vérification | Résultat |
| --- | --- |
| Home Assistant 2026.10.4, suite complète | **171 tests et 113 sous-tests réussis** : client, authentification, entités, configuration, chargement, frontend et attributs du panneau. |
| Home Assistant 2026.12.0, client et entités | **158 tests et 113 sous-tests réussis** : client, authentification, modèles, classes d'entités, enregistrement du frontend et attributs de lecture du panneau. |
| JavaScript | **19 tests réussis** : résolution des entités, appareils multiples, renommages, services autorisés, unités et valeurs invalides. |
| Carte dans Chrome | **13 tests réussis** : interactions, saisie tactile, commandes et rendu sur grand écran et téléphone. |
| Intégration et distribution | **hassfest et HACS réussis** dans le workflow `Validate`. |

Les résultats sont publiés dans les workflows [Tests](https://github.com/brewers-social-club/ha-brewtools-cloud/actions/workflows/tests.yml) et [Validate](https://github.com/brewers-social-club/ha-brewtools-cloud/actions/workflows/validate.yml). Le parcours complet de configuration est testé avec Home Assistant 2026.10.4 ; il n'est pas déclaré testé avec 2026.12.0.

Les tests de navigateur utilisent exclusivement un serveur local et des états Home Assistant simulés. Ils vérifient l'absence de commande à l'initialisation, la validation tactile, le blocage en cas de perte de connexion, les erreurs et l'absence d'état optimiste. Aucune connexion au matériel n'est utilisée. Les [captures du panneau](docs/images/) proviennent de ces tests, avec des données simulées. La démonstration autonome indique également explicitement qu'elle utilise des données simulées.

Les tests de frontend sont lancés avec :

```bash
node --test tests/frontend/test-card-utils.mjs
python tests/frontend/browser_checks.py
```

Le second appel demande Playwright et un navigateur Chromium/Chrome installé. Le chemin d'un navigateur existant peut être fourni par `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH`. La suite Python Home Assistant n'a pas besoin de cette dépendance.

Le premier essai réel de connexion du client Python et de commande sur le B150 reste à effectuer après installation. Les limites matérielles et de protocole décrites ci-dessous restent applicables.

---

# Validation historique de Brewtools Cloud 0.1.0

Date : **4 décembre 2026**.

Cette livraison contient une intégration Home Assistant installable, son code source, ses tests et sa documentation. Les vérifications automatiques réussissent. La connexion avec le client Python et l'exécution des commandes restent à valider de bout en bout sur l'installation Home Assistant et le B150 de l'utilisateur.

## Résultats automatisés

| Environnement | Périmètre | Résultat |
| --- | --- | --- |
| Python 3.14.10, Home Assistant 2026.10.4 | Suite complète : client HTTP, authentification, modèle d'état, entités, configuration, réauthentification, options, registre d'appareils et cycle de chargement | **120 tests réussis**, ainsi que **113 sous-tests** ; aucun échec ni test ignoré. |
| Python 3.14.10, Home Assistant 2026.12.0 | Client HTTP, authentification, modèle d'état et classes d'entités réelles de Home Assistant | **107 tests réussis**, ainsi que **113 sous-tests** ; aucun échec ni test ignoré. |

Les rapports JUnit figurent dans `tests/results-ha-2026.10.xml` et `tests/results-ha-2026.12.xml`. Ils comptabilisent aussi les sous-tests : leurs totaux sont respectivement 233 et 220 cas.

La suite complète emploie `pytest-homeassistant-custom-component==0.13.375`, dont les dépendances fixent Home Assistant à 2026.10.4. Ce paquet de tests n'est pas compatible avec certaines interfaces internes de Home Assistant 2026.12.0. Pour cette raison, le second environnement vérifie le client et les entités ; **le parcours complet de configuration n'y est pas déclaré testé**.

### Ce que couvrent les tests

- Authentification par formulaire JSON, cookies isolés, renouvellement borné de session, erreurs de compte et limitation de requêtes. Les essais HTTP utilisent un serveur TLS local et des réponses de test.
- Découverte des appareils, analyse du tableau de bord Livewire, conservation du document signé, refus des composants, chemins, origines ou unités non reconnus.
- Disponibilité selon l'état Cloud, la fraîcheur de télémétrie, l'autorisation distante et l'écran de fonctionnement manuel.
- Validation des types, bornes et pas des six commandes ; pourcentage de chauffe limité au mode de régulation manuelle.
- Envoi unique d'une commande, traitement des erreurs et absence de répétition automatique après un résultat incertain.
- Confirmation par une nouvelle télémétrie portant un horodatage plus récent et la valeur attendue ; absence de modification optimiste de l'état.
- Maintien de session de lecture auxiliaire : les erreurs transitoires du ping ne masquent pas un tableau de bord valide.
- Création des **22 entités dans le registre réel de Home Assistant**, regroupement sous un appareil, unités et états, recette désactivée par défaut.
- Configuration, détection des doublons, réauthentification dans l'entrée existante, options et rechargement.
- Fermeture du client au déchargement, absence de commande lors du démarrage, temporisation après limitation de requêtes, diagnostics sans identifiants ou secrets.

Les tests ne contactent ni le compte réel ni l'appareil réel. Les fixtures emploient des identifiants, jetons et documents signés fictifs.

## Observations sur le matériel et le service réels

Le tableau de bord authentifié d'un **Brewtools B150 Pro, firmware V2.2.1**, a été consulté dans le navigateur de l'utilisateur. Cela a permis de relever la structure réelle des données, les états de chauffe et de pompe, les températures, le nom de l'appareil, la découverte depuis la liste des systèmes et les contrôles de l'interface.

Les méthodes et paramètres des commandes ont été relevés dans l'interface réelle. Le format des requêtes Livewire a été vérifié dans le script utilisé par le site. Les bornes de consigne observées sont **10 à 90 °C par pas de 0,1 °C**. Les détails et les sources sont consignés dans `docs/PROTOCOL.md`.

**Aucune commande réelle de chauffe, de pompe ou de changement de consigne n'a été envoyée pendant le développement.** L'accès authentifié du navigateur ne constitue pas un essai du formulaire de connexion Python avec les identifiants réels de l'utilisateur.

## Ce qui reste à vérifier après installation

1. Ajouter l'intégration dans Home Assistant avec le compte Brewtools Cloud et sélectionner le B150.
2. Vérifier la connexion, les températures et l'horodatage de dernière réception en les comparant au tableau de bord de la cuve.
3. Vérifier que les commandes deviennent disponibles lorsque la cuve autorise le contrôle distant et affiche son écran de fonctionnement manuel.
4. Effectuer un premier essai de commande en présence de la cuve, dans des conditions adaptées à son fonctionnement, puis vérifier l'état effectif et son retour dans Home Assistant.

Un résultat de commande incertain indique qu'une commande a pu être appliquée sans confirmation reçue. Le code ne la renvoie pas automatiquement.

## Reproduire les tests

Ces commandes concernent le développement du projet. Elles ne sont pas nécessaires pour installer l'intégration dans Home Assistant.

### Suite complète avec Home Assistant 2026.10.4

Depuis la racine du projet, avec `uv` disponible :

```bash
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements-test.txt
.venv/bin/python -m pytest -q
```

### Client et entités avec Home Assistant 2026.12.0

Utiliser un environnement distinct :

```bash
uv venv --python 3.14 .venv-latest
uv pip install --python .venv-latest/bin/python homeassistant==2026.12.0 pytest pytest-asyncio pytest-socket
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv-latest/bin/python -m pytest -p pytest_asyncio.plugin -p pytest_socket -q tests/test_api.py tests/test_session.py tests/test_entities.py tests/test_models.py
```

## Limites de compatibilité

Cette version utilise l'interface web interne de Brewtools Cloud, sans API publique documentée. Sa compatibilité peut évoluer avec le site. Le périmètre observé et implémenté est celui du B150 Pro, en Celsius, avec des commandes pendant le fonctionnement manuel. Les autres appareils, les versions antérieures de Home Assistant et les fonctions de recettes ne sont pas déclarés validés.
