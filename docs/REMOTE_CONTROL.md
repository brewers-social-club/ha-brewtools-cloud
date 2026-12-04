# Gérer l'autorisation de commande à distance

**Home Assistant suit l'autorisation donnée par le Brewtools. Quand elle expire ou est désactivée, l'intégration rend les commandes indisponibles.** Réactivez l'autorisation depuis votre Brewtools avant de reprendre le pilotage. Un blueprint optionnel peut afficher un rappel dans les notifications de Home Assistant, puis l'effacer au retour de l'autorisation.

## Ce que l'on peut connaître

Une durée maximale de **48 heures a été rapportée sur le B150**. Elle ne constitue pas une durée à compter depuis le démarrage de Home Assistant : une session peut être déjà entamée, avoir une durée plus courte ou être renouvelée alors que son état reste actif.

La lecture du tableau de bord Brewtools Cloud d'un B150 sous **V2.2.1, le 4 décembre 2026**, a confirmé un indicateur `isRemoteControlActivated`. L'interface examinée ne fournissait ni date d'expiration, ni durée restante, ni commande de renouvellement vérifiée. Le [journal officiel du logiciel Pro](https://docs.brewtools.com/brewing/pro-series-brewing-system/control-system/changelog) mentionne l'affichage du temps restant d'une session distante ; cela ne prouve pas que cette donnée est transmise dans le tableau de bord Cloud utilisé par cette intégration. Les détails observés sont consignés dans [PROTOCOL.md](PROTOCOL.md).

Le capteur **Contrôle à distance autorisé** représente donc l'autorisation connue, sans compte à rebours. La minuterie de brassage et la date de dernière réception de la cuve ne permettent pas de calculer son échéance. Une reconnexion au compte Cloud ou les requêtes de maintien du suivi en direct ne sont pas des mécanismes vérifiés de prolongation de cette autorisation.

## Comportement dans Home Assistant

| État du capteur | Signification et comportement |
| --- | --- |
| Activé (`on`) | Brewtools signale que le contrôle distant est autorisé. Les autres conditions de commande restent nécessaires : cuve en ligne, données récentes, écran manuel et commandes activées dans les options de l'intégration. |
| Désactivé (`off`) | Brewtools signale que l'autorisation est absente. Elle peut être arrivée à échéance ou avoir été désactivée manuellement. Les commandes de l'intégration deviennent indisponibles. |
| Inconnu ou indisponible | Home Assistant ne dispose pas d'un état exploitable. Cela ne permet pas de conclure à une expiration. |

L'intégration continue de demander les données : les mesures restent consultables tant que Brewtools Cloud fournit des données récentes. Le changement d'autorisation n'est pas interprété comme un ordre d'arrêt de la chauffe ou de la pompe. Vérifiez l'état réel de la cuve avant d'agir.

Pour renouveler l'autorisation, utilisez la fonction de commande à distance sur le Brewtools, comme lors de son activation initiale. Le chemin précis du menu dépend de l'interface et n'a pas été vérifié ici. Après la prochaine réception de données, le capteur repasse à l'état activé si Brewtools confirme l'autorisation. **Aucune commande précédente n'est rejouée automatiquement.**

## Installer le rappel optionnel

Le rappel utilise une [notification persistante Home Assistant](https://www.home-assistant.io/integrations/persistent_notification/), visible dans son interface. Il n'envoie ni e-mail, ni notification mobile, ni commande à la cuve. L'installation de l'intégration seule n'active pas ce rappel.

### Importer le blueprint

[**Importer le blueprint dans Home Assistant**](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fbrewers-social-club%2Fha-brewtools-cloud%2Fmain%2Fblueprints%2Fautomation%2Fbrewtools_remote_control.yaml)

Si nécessaire, renseignez l'adresse de votre instance Home Assistant dans My Home Assistant. Vous pouvez aussi ouvrir **Paramètres → Automatisations et scènes → Blueprints → Importer un blueprint**, puis coller cette URL :

```text
https://raw.githubusercontent.com/brewers-social-club/ha-brewtools-cloud/main/blueprints/automation/brewtools_remote_control.yaml
```

Pour une installation manuelle, copiez le fichier [brewtools_remote_control.yaml](../blueprints/automation/brewtools_remote_control.yaml) dans :

```text
/config/blueprints/automation/brewtools_cloud/brewtools_remote_control.yaml
```

Créez les dossiers s'ils n'existent pas, puis rechargez les automatisations. Le blueprint utilise la même version minimale que l'intégration : Home Assistant **2026.10.4**.

### Choisir le bon capteur et enregistrer

1. Ouvrez le blueprint **Brewtools — autorisation distante à renouveler** et créez une automatisation.
2. Dans **Contrôle à distance autorisé**, sélectionnez le capteur de votre cuve portant ce nom. La liste est limitée aux capteurs binaires de Brewtools Cloud, mais contient aussi les états de connexion, de chauffe, de pompe et de minuterie : choisissez bien l'autorisation distante.
3. Enregistrez l'automatisation et laissez-la activée. Créez une automatisation par cuve si vous en utilisez plusieurs.
4. Pour évaluer immédiatement l'état actuel, utilisez une fois **Exécuter les actions** dans le menu de l'automatisation. Cela applique uniquement la logique de notification : si l'autorisation est déjà désactivée, le rappel apparaît après 30 secondes. Cette action est aussi utile après un rechargement des automatisations lorsque l'état n'a pas changé.

Le nom complet et l'identifiant de l'entité dépendent du nom donné à votre appareil et de vos personnalisations. Vous pouvez les vérifier dans **Paramètres → Appareils et services → Brewtools Cloud → votre cuve → Contrôle à distance autorisé**. Aucun identifiant d'entité particulier n'est requis par le blueprint.

## Quand le rappel apparaît

| Situation | Résultat |
| --- | --- |
| Le capteur reste à `off` pendant 30 secondes | Une notification indique que l'autorisation est désactivée et invite à la vérifier sur le Brewtools. |
| Home Assistant démarre avec un état connu `off` | Le même délai de 30 secondes s'applique. |
| Après une perte de connexion, le capteur revient à `off` | Le même délai de 30 secondes s'applique. |
| Le capteur passe à `unknown` ou `unavailable` pendant l'attente | L'attente est annulée ; aucune nouvelle notification n'est créée. |
| Seul un attribut du capteur change | Le délai en cours n'est pas remis à zéro. |
| Le capteur passe à `on` | La notification de cette entité est effacée et toute attente en cours est annulée. |

Le délai commence lorsque Home Assistant connaît l'état désactivé, auquel s'ajoute donc le délai normal d'actualisation de l'intégration. Il filtre les changements brefs ; il ne représente pas un délai d'expiration Brewtools. Chaque entité utilise un identifiant de notification stable, ce qui évite l'accumulation de rappels identiques.

Une notification déjà affichée reste présente si la connexion se perd ensuite : une absence de données ne prouve pas que l'autorisation a été renouvelée. Vous pouvez la fermer manuellement. Elle pourra réapparaître à un prochain démarrage ou retour à l'état désactivé. Désactiver l'automatisation arrête les rappels ; une notification existante peut être fermée dans l'interface Home Assistant.

Ce rappel intervient **après la désactivation observée**. Une alerte fiable avant l'échéance ou un renouvellement automatique nécessiteraient une échéance ou une commande documentée que l'interface examinée ne fournit pas. Aucun compte à rebours de 48 heures n'est inventé.

## Références Home Assistant

- [Schéma des blueprints](https://www.home-assistant.io/docs/blueprint/schema/) et [sélecteur d'entité](https://www.home-assistant.io/docs/blueprint/selectors/#entity-selector).
- [Déclencheur de changement d'état](https://www.home-assistant.io/triggers/state/) : `to: null` ignore les seuls changements d'attributs.
- [Déclencheur au démarrage de Home Assistant](https://www.home-assistant.io/triggers/homeassistant/).
- [Notifications persistantes](https://www.home-assistant.io/integrations/persistent_notification/) : création et suppression par identifiant.

Le schéma et les scénarios de notification sont vérifiés dans un environnement Home Assistant **2026.12.0** avec des états simulés, sans requête vers Brewtools ni commande matérielle. Ce contrôle ne remplace pas un essai du rappel sur votre propre installation.
