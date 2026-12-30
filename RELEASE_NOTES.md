## Intuis Énergie 1.0.0 · Première version stable

Cette version reprend le code de la bêta 2. Elle suit la consommation des radiateurs Intuis Connect par pièce, sans modifier les consignes de chauffage.

- **Mise à jour depuis la bêta** — Mets à jour dans Marketplace ou HACS et conserve l’entrée existante. Les capteurs et les statistiques horaires gardent leurs identifiants. Redémarre Home Assistant si demandé.
- **Tableau Énergie** — Active l’import horaire et sélectionne une série par pièce. Le capteur du jour inclut les valeurs provisoires. Les corrections remplacent les valeurs précédentes lors de la relecture du jour et des deux jours précédents.
- **Première installation** — Home Assistant 2026.12.2 ou ultérieur, une passerelle NMG et un client OAuth autorisé sont nécessaires. Aucun secret n’est fourni.

[Guide en français](https://github.com/TraXXX86/ha-intuis-energy/blob/v1.0.0/README.md) · [Ouvrir dans Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=TraXXX86&repository=ha-intuis-energy&category=integration)

## Intuis Énergie 1.0.0 · First stable release

This release promotes the beta 2 integration without changing its runtime behavior. Update in Marketplace or HACS and keep the existing entry and Energy dashboard configuration. The integration preserves sensor and statistic identifiers. Restart Home Assistant if prompted.

Daily energy includes provisional values. Optional hourly statistics reconcile late corrections. New installations require Home Assistant 2026.12.2 or newer, one NMG gateway and an authorized OAuth client.

[English guide](https://github.com/TraXXX86/ha-intuis-energy/blob/v1.0.0/README.en.md) · For manual installation, extract **intuis-energy-1.0.0.zip** into the Home Assistant configuration directory and restart.
