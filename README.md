# 📈 PulseCap v3 — Outil Boursier Personnel, Recherche Mondiale & Cap 100k€

Application web mobile (**PWA**, installable sur iPhone & Android façon Baggr) avec **recherche boursière mondiale en direct**, ajout 1-clic en Watchlist ou Portefeuille et mise à jour automatique gratuite via **GitHub Actions + Python (`yfinance`)**.

## ✨ Nouveautés v3
- **Onglet `🔍 Explorer` (Recherche mondiale)** : recherchez n'importe quelle action ou ETF (Paris, US, Europe, Asie, Canada, Australie…) par nom ou ticker via **Yahoo Finance en direct** (+ clé **Finnhub gratuite** optionnelle + catalogue intégré de 100 grandes valeurs PEA/CTO utilisable même hors-ligne).
- **Prévisualisation avant ajout (façon Baggr)** : cours actuel, variation du jour, range 52 semaines, courbe 1 an, détection automatique PEA/CTO, secteur macro et **simulation en direct du Score Équilibrage (`/50`)** face à votre portefeuille avant d'ajouter la valeur.
- **Ajout 1-clic** vers `⭐ Watchlist Prioritaire`, `📦 Watchlist 2` ou `💼 Portefeuille`.
- **Synchronisation automatique de vos nouvelles valeurs vers GitHub (`custom_tickers.json`)** : optionnelle via un token GitHub gratuit dans ⚙️ (ou copie 1-clic du JSON) pour que `update_data.py` calcule aussi la régression ±1σ/±2σ, l'historique PER/P-FCF et les buybacks de chaque action que vous ajoutez !

---

## 🚀 Déploiement en 5 minutes (100 % gratuit)

### Étape 1 — Créer le dépôt GitHub
1. Connectez-vous sur **github.com** → **+** → **New repository**.
2. Nommez-le `pulsecap`, laissez en **Public** (requis pour GitHub Pages gratuit) → **Create repository**.

### Étape 2 — Importer les fichiers du kit
1. Décompressez `PulseCap_v3_GitHub_Kit.zip`.
2. Sur GitHub, cliquez sur **uploading an existing file** et glissez tous les fichiers (y compris `.github/workflows/update.yml` et `custom_tickers.json`) → **Commit changes**.

### Étape 3 — Activer la mise à jour automatique
1. **Settings** → **Actions** → **General** → *Workflow permissions* → cochez **Read and write permissions** → **Save**.
2. Onglet **Actions** → **PulseCap — Mise à jour automatique** → **Run workflow**.

### Étape 4 — Activer GitHub Pages & installer sur téléphone
1. **Settings** → **Pages** → *Branch* : **`main`**, dossier **`/ (root)`** → **Save**.
2. Ouvrez `https://<votre-pseudo>.github.io/pulsecap/` sur votre téléphone :
   - **iPhone (Safari) :** Partager → **Sur l'écran d'accueil**.
   - **Android (Chrome) :** Menu ⋮ → **Installer l'application**.

### Étape 5 (Optionnelle) — Activer la synchro directe des nouvelles valeurs depuis le téléphone
1. Sur GitHub : icône profil → **Settings** → **Developer settings** → **Personal access tokens** → **Fine-grained tokens** → **Generate new token**.
2. Limitez-le au seul dépôt `pulsecap` avec la permission **Contents: Read and write** (et **Actions: Read and write** si vous voulez déclencher la MAJ depuis le téléphone).
3. Dans l'appli PulseCap, ouvrez **⚙️ Paramètres**, renseignez `pseudo/pulsecap` et collez votre token (stocké uniquement dans votre téléphone). Désormais, chaque valeur ajoutée via `🔍 Explorer` est enregistrée dans `custom_tickers.json` sur GitHub automatiquement !
