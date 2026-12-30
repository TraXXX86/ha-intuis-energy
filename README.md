<img src="custom_components/intuis_energy/brand/icon.png" width="82" alt="">

# Intuis Énergie

[English guide](README.en.md) · [Version stable 1.0.0](https://github.com/TraXXX86/ha-intuis-energy/releases/tag/v1.0.0) · [Licence MIT](LICENSE)

Suis la consommation de tes radiateurs Intuis Connect par pièce dans Home Assistant. Cette intégration communautaire fonctionne en lecture seule, sans Node-RED. Tes thermostats continuent de piloter le chauffage.

## Avant de commencer

Il te faut **Home Assistant 2026.12.2 ou plus récent** et une maison Intuis Connect avec **une seule passerelle NMG** et des pièces nommées. Cette version a été testée en heures pleines et heures creuses.

**L’e-mail et le mot de passe suffisent-ils ?** Oui, si le client OAuth est déjà configuré. Sinon, il te faut aussi un identifiant et un secret qui permettent à l’intégration de lire tes données Intuis. Aucune clé n’est fournie.

| Ta situation | Que préparer ? |
| --- | --- |
| Tu as un client OAuth autorisé pour Intuis | Son identifiant `client_id` et son secret `client_secret`. |
| Tu utilisais Node-RED | Dans ton propre flux Intuis, retrouve ces deux valeurs dans les paramètres envoyés à `/oauth2/token`. Elles peuvent s’appeler `ClientId` et `ClientSecret`. |
| Tu as uniquement un compte Intuis Connect | Demande à [l’assistance Intuis](https://intuis.fr/aide-contact) si un accès en lecture est disponible pour toi. Nous n’avons pas identifié de procédure publique pour créer ce client. |

**Déjà sur la bêta ?** Mets à jour Intuis Énergie depuis Marketplace ou HACS. Conserve l’entrée existante et les séries du tableau Énergie. Redémarre Home Assistant si la mise à jour le demande. La version 1.0.0 conserve le fonctionnement de la bêta 2 et les identifiants de tes capteurs.

## 1. Installer avec Marketplace

1. [Ouvre Intuis Énergie dans Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=TraXXX86&repository=ha-intuis-energy&category=integration). Connecte GitHub si demandé et confirme l’ajout du dépôt personnalisé.
2. Sur la fiche **Intuis Énergie**, sélectionne la version stable et clique sur **Installer**.
3. Si le formulaire s’ouvre, continue directement. Sinon, redémarre Home Assistant si demandé, puis [ouvre le formulaire](https://my.home-assistant.io/redirect/config_flow_start/?domain=intuis_energy) ou va dans **Paramètres → Appareils et services → Ajouter une intégration → Intuis Énergie**.

Si le premier lien ne fonctionne pas, ouvre **Paramètres → Marketplace → Ajouter grâce à un lien** et colle `https://github.com/TraXXX86/ha-intuis-energy`. [Marketplace](https://www.home-assistant.io/integrations/marketplace/) remplace HACS sur les versions compatibles.

## 2. Connecter ton compte

1. Saisis ton **adresse e-mail** et ton **mot de passe** Intuis Connect.
2. Dans **Paramètres avancés**, renseigne **Identifiant du client OAuth** et **Secret du client OAuth**. Laisse ces champs vides si ton client est déjà enregistré.
3. Clique sur **Valider**, choisis ta maison et vérifie le nombre de pièces entre parenthèses. Laisse **Importer les statistiques horaires dans Recorder** décoché pendant la vérification. Valide et termine.

Home Assistant conserve les identifiants localement. Protège tes sauvegardes et ne publie jamais tes identifiants.

## 3. Vérifier les capteurs

Dans **Paramètres → Appareils et services → Intuis Énergie**, ouvre un appareil. Les radiateurs d’une même pièce sont regroupés.

| Capteur | Ce que tu dois voir |
| --- | --- |
| **Énergie du jour** | Le cumul provisoire en kWh depuis minuit. Les attributs détaillent les deux tarifs. |
| **Dernière mesure Intuis** | Le milieu du dernier créneau reçu. Une mesure à 9 h 30 couvre la période de 9 h à 10 h. |

Compare une pièce avec l’application Intuis sur la même période, en additionnant les deux tarifs. Pour consulter uniquement les capteurs, tu peux t’arrêter ici.

## 4. Ajouter les radiateurs au tableau Énergie

1. Sur la fiche **Intuis Énergie**, clique sur **Configurer**. Coche **Importer les statistiques horaires dans Recorder** et valide. Garde l’intervalle de **15 minutes** pour commencer.
2. Après le premier import, ouvre **Énergie → Modifier le tableau de bord → Électricité → Appareils électriques individuels → Ajouter un appareil**.
3. Dans **Consommation de l’appareil**, recherche `Intuis`. Sélectionne **Intuis · nom de la pièce · Énergie horaire**. Laisse le champ de puissance vide et clique sur **Enregistrer**.
4. Répète une fois par pièce. Vérifie le résultat dans **Énergie → Électricité → Appareils individuels**.

**Pour éviter les doublons**, ajoute uniquement la série horaire de chaque pièce. Évite de cumuler cette série avec **Énergie du jour** ou un ancien relevé Node-RED des mêmes radiateurs. Garde ton compteur général dans les connexions au réseau.

## Questions fréquentes

**Pourquoi le tableau affiche-t-il moins que le capteur du jour ?** Intuis peut publier plusieurs heures ensemble. Pour la tranche de 9 h à 10 h, l’import attend au moins 10 h 15 **et** une mesure plus récente. Les corrections reçues lors de la relecture du jour et des deux jours précédents remplacent les valeurs concernées.

**Je ne vois que « Énergie du jour ».** Vérifie que Recorder et l’import horaire sont actifs. Dans les attributs de **Dernière mesure Intuis**, cherche `dernier_debut_importe`. Si une date apparaît, recharge la page Énergie. L’attribut `statistique_horaire` indique la série à sélectionner.

**J’ai changé de mot de passe.** Sur l’entrée existante, choisis **⋮ → Reconfigurer**. Saisis ton e-mail et ton nouveau mot de passe. Le client OAuth enregistré sera réutilisé.

[Installation manuelle, import JSON et dépannage](https://github.com/TraXXX86/ha-intuis-energy/blob/main/docs/avance.md) · [Aide sur les appareils individuels](https://www.home-assistant.io/docs/energy/individual-devices/) · [Signaler un problème](https://github.com/TraXXX86/ha-intuis-energy/issues)
