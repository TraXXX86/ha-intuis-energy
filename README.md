<img src="custom_components/intuis_energy/brand/icon.png" width="82" alt="">

# Intuis Énergie

[English documentation](README.en.md) · [Première bêta](https://github.com/TraXXX86/ha-intuis-energy/releases/tag/v0.1.0b1) · [Licence MIT](LICENSE)

Suis la consommation électrique de tes radiateurs Intuis Connect par pièce dans Home Assistant. L’intégration lit les heures pleines et les heures creuses. Elle fonctionne sans Node-RED et laisse les thermostats existants piloter le chauffage.

**Version bêta communautaire.** Le service cloud Intuis peut changer ou publier des données tardives. Vérifie les capteurs avec ton application avant d’activer l’import dans le tableau Énergie.

## Avant de commencer

- Home Assistant **2026.12.2** ou version plus récente. Les tests de la bêta utilisent 2026.12.2.
- Une maison Intuis Connect avec une passerelle NMG et des pièces nommées. Vérifier la compatibilité pour les installations à plusieurs passerelles ou les autres contrats tarifaires avant utilisation.
- Ton compte Intuis Connect **et** un identifiant et un secret de client OAuth autorisé à lire tes données. Ces deux valeurs sont distinctes de tes identifiants de connexion. Si tu ne disposes pas de ce client, le compte seul ne permet pas de configurer cette bêta. Aucune clé n’est distribuée.

## Installation avec HACS

[Ajouter ce dépôt à HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=TraXXX86&repository=ha-intuis-energy&category=integration)

1. Dans HACS, ouvre le menu **⋮ → Dépôts personnalisés**. Ajoute `https://github.com/TraXXX86/ha-intuis-energy` en catégorie **Intégration**.
2. Ouvre **Intuis Énergie**, puis **Télécharger**. Affiche les versions bêta si nécessaire et sélectionne `v0.1.0b1`. Si le sélecteur ne propose pas cette préversion, utilise l’installation manuelle ci-dessous.
3. Redémarre Home Assistant.

### Installation manuelle

Télécharge [intuis-energy-0.1.0b1.zip](https://github.com/TraXXX86/ha-intuis-energy/releases/download/v0.1.0b1/intuis-energy-0.1.0b1.zip). Décompresse ce fichier à la racine du dossier de configuration de Home Assistant. Vérifie que le fichier `/config/custom_components/intuis_energy/manifest.json` existe, puis redémarre.

## Connexion

Ouvre **Paramètres → Appareils et services → Ajouter une intégration → Intuis Énergie**.

| Champ | Valeur à saisir |
| --- | --- |
| Adresse e-mail | Adresse du compte Intuis Connect |
| Mot de passe | Mot de passe de ce compte |
| Identifiant du client OAuth | Identifiant du client autorisé |
| Secret du client OAuth | Secret associé au même client |

Le formulaire masque les trois derniers champs. Home Assistant conserve ces valeurs dans sa configuration. Protège les sauvegardes. L’intégration se connecte au service Intuis avec le droit de lecture `read_muller`. Ne partage jamais les informations de connexion dans un ticket ou une capture d’écran.

Choisis ta maison et laisse **Importer les statistiques horaires dans Recorder** désactivé pour commencer. Pour changer tes identifiants, ouvre **⋮ → Reconfigurer** sur l’entrée existante et saisis de nouveau les quatre valeurs. La maison doit rester la même. En cas d’échec, les anciens paramètres sont conservés.

## Lire les capteurs

Chaque pièce Intuis fournit deux capteurs. Si plusieurs radiateurs partagent une même pièce, la mesure les regroupe.

| Capteur | Interprétation |
| --- | --- |
| Énergie du jour | Cumul provisoire en kWh depuis minuit local, avec détail par tarif et décompte des heures manquantes dans les attributs. |
| Dernière mesure Intuis | Heure au milieu du dernier créneau transmis. L’attribut `derniere_lecture` indique quand l’intégration a interrogé le service. |

Par exemple, une mesure horodatée à 9 h 30 couvre 9 h à 10 h. Le service peut la corriger plusieurs heures après sa première publication. Un créneau absent reste inconnu. Un zéro explicite est conservé.

## Tableau Énergie

1. Compare les capteurs à l’application Intuis, sur la même période et avec les deux tarifs.
2. Ouvre **Configurer** sur l’intégration et active l’import horaire. Recorder doit être actif. L’intervalle de consultation est réglable de 15 à 360 minutes, avec 15 minutes par défaut.
3. Après la première synchronisation, sélectionne les séries **Intuis · pièce · Énergie horaire** dans les appareils individuels du tableau Énergie. Leur identifiant commence par `intuis_energy:energy_` et figure dans les attributs du capteur de dernière mesure.

**Pour éviter un double comptage**, ajoute une seule série par pièce. Évite de cumuler les mêmes usages avec un capteur quotidien, un ancien import ou un autre cumul de chauffage.

L’import attend une mesure plus récente et au moins 15 minutes après la fin de chaque heure. Les heures sont indexées en UTC. Le calcul relit le jour courant et les deux jours précédents, remplace les valeurs corrigées, recalcule les cumuls suivants et vérifie leur enregistrement. Une interruption peut déclencher une relecture supplémentaire par périodes de sept jours. Une correction plus ancienne que la fenêtre de relecture peut nécessiter un rattrapage manuel.

Désactiver l’import arrête les futures écritures et préserve les statistiques existantes. Pour retirer l’intégration, supprime l’entrée dans Home Assistant puis désinstalle le composant depuis HACS ou retire son dossier et redémarre.

## Contribuer

Les [tests](README.en.md#development) utilisent des données fictives. Pour signaler un problème, indique les versions, les étapes et le comportement attendu dans [Issues](https://github.com/TraXXX86/ha-intuis-energy/issues). Retire les noms de pièces, les identifiants et les données de consommation avant de partager un extrait de journal.
