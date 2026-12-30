# Options avancées d’Intuis Énergie

[Retour au guide de configuration](../README.md)

La saisie dans Home Assistant suffit pour une installation classique. Ces options servent à installer le composant sans Marketplace ou à réutiliser un client OAuth existant.

## Installer sans Marketplace

Télécharge [l’archive de la version 1.0.0](https://github.com/TraXXX86/ha-intuis-energy/releases/download/v1.0.0/intuis-energy-1.0.0.zip). Décompresse-la à la racine du dossier de configuration de Home Assistant. Vérifie que le fichier `/config/custom_components/intuis_energy/manifest.json` existe, puis redémarre Home Assistant. [Ouvre la configuration d’Intuis Énergie](https://my.home-assistant.io/redirect/config_flow_start/?domain=intuis_energy).

## Préconfigurer le client OAuth

Crée le fichier `/config/intuis_energy.local.json` sur Home Assistant. Remplace les deux valeurs fictives par celles de ton client autorisé.

```json
{
  "client_id": "IDENTIFIANT_A_REMPLACER",
  "client_secret": "SECRET_A_REMPLACER"
}
```

Ce fichier accepte uniquement ces deux clés. Saisis ensuite ton e-mail et ton mot de passe dans le formulaire en laissant les paramètres avancés vides. Une fois la maison configurée, l’entrée Home Assistant conserve les identifiants. Tu peux retirer ce fichier si tu n’en as plus besoin pour une autre installation.

## Importer un fichier une seule fois

À la première connexion, ouvre **Paramètres avancés → Importer un fichier JSON local**. Choisis l’un des formats suivants.

| Clés du fichier | Champs à remplir dans le formulaire |
| --- | --- |
| `client_id`, `client_secret` | E-mail et mot de passe |
| `client_id`, `client_secret`, `username`, `password` | Aucun. La valeur de `username` est ton adresse e-mail Intuis. |

Utilise un objet JSON de 16 Kio maximum avec des valeurs texte et sans clés supplémentaires. Ne sélectionne jamais un export complet de Node-RED. Home Assistant supprime la copie importée après lecture, même si sa validation échoue. Si tu dois réessayer, sélectionne à nouveau le fichier.

Garde ces fichiers hors du dossier public `www` et de tout dépôt Git. Supprime les copies temporaires après la configuration. Protège tes sauvegardes Home Assistant.

## Comprendre l’historique

- Le client demande le droit de lecture `read_muller`. Il conserve les jetons en mémoire et utilise le mot de passe au démarrage ou si le renouvellement est indisponible ou refusé.
- L’intervalle de consultation est réglable de 15 à 360 minutes. L’attribut `derniere_lecture` indique le dernier relevé de l’intégration. La date du capteur **Dernière mesure Intuis** dépend des données publiées par le service.
- Le premier import porte sur le jour courant et les deux jours précédents, selon le fuseau de la maison. Seuls les créneaux terminés, suivis d’une mesure plus récente et respectant la marge de 15 minutes sont importés. Un créneau absent reste inconnu. Un zéro explicite est conservé.
- Chaque heure est identifiée en UTC, y compris au changement d’heure. Une correction plus ancienne que la fenêtre de relecture peut nécessiter un rattrapage manuel. Après une interruption prolongée, l’intégration peut récupérer jusqu’à sept jours supplémentaires par consultation. L’attribut `rattrapage_en_cours` indique les pièces concernées.
- Désactiver l’import arrête les futures écritures et préserve les statistiques existantes. Pour retirer l’intégration, supprime son entrée dans Home Assistant, désinstalle le composant depuis Marketplace ou retire son dossier, puis redémarre.

## Dépannage

| Symptôme | Vérification |
| --- | --- |
| La connexion est refusée | Essaie de te connecter à l’application Intuis. Vérifie que les deux valeurs OAuth appartiennent au même client. Un jeton d’accès ou de renouvellement ne convient pas à ces champs. |
| Aucune maison compatible | Vérifie que ton compte a accès à la maison, que ses pièces ont un nom et qu’elle comporte une seule passerelle de type NMG. |
| Le fichier est refusé | Vérifie les noms des clés, les guillemets doubles et les paires de champs. Renseigne chaque valeur une seule fois et sélectionne à nouveau le fichier. |
| Les séries horaires sont absentes | Vérifie que Recorder fonctionne et que l’import horaire est activé. Si `import_en_erreur` est vrai sur **Dernière mesure Intuis**, consulte **Paramètres → Système → Journaux**. Sinon, attends un créneau complet et une mesure plus récente, puis recharge le tableau. |

## Demander de l’aide

Dans un [signalement](https://github.com/TraXXX86/ha-intuis-energy/issues), indique les versions de Home Assistant et d’Intuis Énergie, l’étape qui bloque et le message d’erreur. Retire les adresses, noms de pièces, identifiants, jetons et consommations de tes captures et journaux.
