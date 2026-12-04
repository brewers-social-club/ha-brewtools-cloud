# Contribuer à Brewtools Cloud pour Home Assistant

Les corrections, traductions et retours d’installation sont les bienvenus. Le projet est expérimental et s’appuie sur l’interface web interne de Brewtools Cloud.

## Décrire un problème

Créez une [issue](https://github.com/brewers-social-club/ha-brewtools-cloud/issues) en indiquant :

- La version de l’intégration et de Home Assistant.
- Le modèle Brewtools et sa version de firmware.
- Les étapes pour reproduire le problème, le résultat attendu et le résultat observé.
- Le message d’erreur et, si utile, les diagnostics fournis par l’intégration.

N’incluez pas d’identifiants de connexion, de mots de passe, de cookies, de jetons CSRF, de fichiers `.storage` ou de captures réseau authentifiées brutes. Les fixtures du dépôt doivent rester fictives.

## Préparer une modification

1. Créez un fork et une branche pour la modification.
2. Gardez les échanges réseau asynchrones et les commandes explicites.
3. Ajoutez ou adaptez les tests lorsque la modification concerne l’authentification, les formats du Cloud, les conditions de contrôle ou la confirmation des commandes.
4. Mettez à jour le README si le comportement visible change, puis ouvrez une pull request avec le problème corrigé, la solution et les vérifications réalisées.

La référence de protocole est [docs/PROTOCOL.md](docs/PROTOCOL.md). Pour une nouvelle commande ou un nouveau modèle, documentez les champs et contrôles observés dans une source vérifiable ; ne déduisez pas un format d’écriture à partir du seul nom d’un champ de lecture.

## Exécuter les tests

Depuis la racine du dépôt, avec Python 3.14 et `uv` :

```bash
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements-test.txt
.venv/bin/python -m pytest -q
```

Le paquet de test déclaré dans `requirements-test.txt` fixe Home Assistant à **2026.10.4**. Il sert à tester le parcours de configuration et les plateformes réelles. Un second environnement vérifie le client et les entités sur **2026.12.0** : la procédure et les limites exactes figurent dans [VALIDATION.md](VALIDATION.md).

Les tests utilisent des échanges simulés et un serveur TLS local. Ils ne nécessitent aucun compte Brewtools Cloud ni appareil connecté. Un essai réel de chauffe ou de pompe doit rester une étape distincte, explicitement décrite dans le retour de validation.

## Comportements à préserver

- Aucune restauration automatique des sorties au démarrage ou au rechargement.
- Une commande n’est envoyée qu’une fois ; l’absence de confirmation ne provoque pas de nouvel envoi.
- Les commandes exigent une télémétrie récente, l’autorisation distante et l’écran de fonctionnement manuel.
- La confirmation repose sur un état effectivement relu, avec un horodatage plus récent.
- Les diagnostics et journaux ne doivent pas exposer de secrets.

## Licence des contributions

En proposant une contribution, vous acceptez qu’elle soit distribuée sous la [licence MIT du projet](LICENSE).
