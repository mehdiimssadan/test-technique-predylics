# Mon test technique : deux petits robots WhatsApp

Dans ce projet, il y a **deux robots**. Ils lisent des messages WhatsApp et répondent tout seuls.

- **Robot 1 (PIOLET)** : prend des commandes de plaques de construction.
- **Robot 2 (médecin)** : renvoie à un patient son ordonnance quand il envoie son résultat d'analyse.

## Le principe des deux robots

> **L'IA comprend. Le code décide.**

Une IA comprend très bien « finalement cinq plaques hydrofuges grand format ». Mais elle peut se tromper en maths ou inventer un destinataire. Donc :

- l'IA sert seulement à **comprendre** ce que veut la personne ;
- tout ce qui touche à l'argent, au stock ou à un document médical est fait par du **code simple, vérifié par des tests** ;
- au moindre doute, le robot **ne fait rien** : il pose une question ou prévient une personne.

---

## Où trouver chaque livrable

| Livrable | Où | État |
|---|---|---|
| Lien GitHub avec les deux exercices | ce dépôt | Fait |
| **Robot 1 :** catalogue (modifiable) | `piolet/catalogue.json` | Fait |
| Robot 1 : calcul des plaques et des prix | `piolet/devis.py` | Fait et testé |
| Robot 1 : devis, remplacement, validation, annulation, stock | `piolet/commandes.py` | Fait et testé |
| Robot 1 : l'IA qui comprend les messages (Gemini) | `piolet/agent.py` | Fait et testé avec un faux modèle. Essai avec le vrai Gemini : **[À CONFIRMER]** |
| Robot 1 : messages vocaux | `piolet/vocal.py` | Fait et testé avec un faux modèle. Essai réel : **[À CONFIRMER]** |
| Robot 1 : réception et réponse WhatsApp | `piolet/traitement.py`, `piolet/app.py` | Fait et testé automatiquement. Essai réel : **[À CONFIRMER]** |



| **Robot 2 :** réception des messages | `medecin/app.py` | Fait et essayé sur WhatsApp |
| Robot 2 : règles de décision | `medecin/logic.py` | Fait et essayé sur WhatsApp |
| Robot 2 : liste des patients (modifiable) | `medecin/config.json` | Fait |
| Robot 2 : ordonnances autorisées (modifiables) | `medecin/ordonnances/` | Fait |
| Le facteur WhatsApp des deux robots | `common/whatsapp.py` | Fait |
| Liaison compte WhatsApp et application Meta | `abonner.py` | Fait et essayé |
| Contrôles automatiques et PDF d'essai | `tests/` | **[À CONFIRMER : 54 contrôles réussis]** |
| Plan Google Cloud (Terraform) | `infra/main.tf` | Proposé, jamais lancé |
| Boîte d'emballage (Docker) | `Dockerfile` | Construite avec succès par GitHub |
| Gardien automatique (CI/CD) | `.github/workflows/ci.yml` | Testé : tâches vertes sur GitHub |

---

# Robot 1 : le vendeur de plaques (PIOLET)

## L'histoire

PIOLET vend du matériel de construction. Un chef de chantier a besoin de plaques pour un mur. Il écrit sur WhatsApp, du premier message jusqu'à la confirmation, dans le même fil.

1. Il écrit (ou dit dans un vocal) : « Il me faut sept mètres carrés de plaques standard. »
2. Le robot calcule et envoie le **devis 1**.
3. Il change d'avis : « Non, finalement cinq plaques hydrofuges grand format. »
4. Le robot envoie le **devis 2**, qui **remplace** le devis 1 :
   *« Devis 2 • Remplace le devis 1. Hydrofuge grand format (HYD), 5 pièce(s) à 14,80 € chacune. Total à payer 74,00 €. Pour commander, écrivez ou dites « Je valide le devis 2 ». Vous pouvez aussi modifier la demande ou répondre « Annuler ». »*
5. Il écrit : « Je valide le devis 2. » Le robot répond : **« Votre commande est confirmée ! »** et met les plaques de côté dans le stock.

## Le catalogue

Il est dans `piolet/catalogue.json` : on change produits, prix et stock sans toucher au code.

| Référence | Produit | Surface par plaque | Prix | Stock |
|---|---|---|---|---|
| STD | Standard | 3 m² | 9,20 € | 40 |
| HYD | Hydrofuge grand format | 3 m² | 14,80 € | 12 |
| MINI | Hydrofuge compacte | 1,5 m² | 8,90 € | 20 |

## Comment le robot traite un message

1. **Meta envoie le message** au robot (`piolet/app.py`). Le robot vérifie une signature secrète : une fausse requête est refusée. Les messages destinés à un autre numéro sont ignorés.
2. **Message déjà vu ?** Si le même message arrive deux fois, il n'est traité qu'une fois (`piolet/traitement.py`).
3. **Note vocale ?** Elle est téléchargée, puis transcrite en texte par Gemini (`piolet/vocal.py`).
4. **Comprendre.** Gemini lit le texte et les derniers échanges avec ce client, et dit ce qu'il veut : nouveau devis, validation, annulation ou question (`piolet/agent.py`). Il ne calcule rien.
5. **Vérifier et calculer.** Le code contrôle la demande, calcule les plaques et les prix (`piolet/devis.py`) et gère devis et stock (`piolet/commandes.py`).
6. **Répondre** dans le même fil WhatsApp.

Les images et autres types de messages reçoivent une réponse polie : le robot comprend seulement le texte et les notes vocales.

## Les règles de prudence (toutes testées)

| Situation | Ce que fait le robot |
|---|---|
| 7 m² de plaques standard (3 m² chacune) | **3 plaques** : on ne vend pas un bout de plaque. Total 27,60 € |
| « Plaques hydrofuges » sans dire laquelle (HYD ou MINI ?) | Pose une question, **ne crée aucun devis** |
| Le client change d'avis | Le nouveau devis rend l'ancien caduc |
| Le client valide un ancien devis | Refusé. Il indique le devis valable. **Rien n'est réservé** |
| Le client valide deux fois | La commande n'est réservée qu'**une seule fois** |
| Un autre client a pris la dernière plaque entre-temps | Refus, rien n'est réservé : le stock est revérifié à la validation |
| Commande avec plusieurs produits dont un manque | **Tout ou rien** |
| Modification impossible (stock insuffisant) | L'ancien devis reste valable |
| L'IA dit « valider » mais le client n'a pas écrit « valide » ou « confirme » | Le robot redemande la phrase de confirmation |
| L'IA annonce un prix dans sa question | La phrase est remplacée par une question sans prix |
| L'IA invente une référence de produit | Refusé par le catalogue |
| Gemini est en panne | Message poli, rien n'est modifié, la vraie erreur est notée dans les journaux |
| Message vocal illisible | Message poli, rien n'est modifié |
| Deux clients différents | Chacun a ses devis et son historique : ils ne se mélangent jamais |

## Choix techniques à retenir

- **Les prix sont en centimes entiers** : les nombres à virgule font des erreurs d'arrondi (0,1 + 0,2 n'est pas exactement 0,3).
- **Les surfaces utilisent `Decimal`** : 3,01 m² donne bien 2 plaques et non 1.
- **Le stock se vérifie à la validation**, pas seulement quand on fait le devis.
- **Chaque client a son propre historique** de messages.

---

# Robot 2 : le facteur des ordonnances (médecin)

## L'histoire

Un médecin reçoit sur WhatsApp les résultats d'analyses de ses patients (un papier en PDF). Il veut leur renvoyer leur **ordonnance** (un autre PDF), préparée et autorisée à l'avance pour chaque patient.

## Comment le robot décide

1. Un patient envoie son résultat d'analyse en PDF.
2. Le robot regarde **qui l'a envoyé** (son numéro de téléphone).
3. Il lit le PDF et trouve le **code du patient** (par exemple `P01`).
4. Il vérifie que **trois choses vont ensemble** : le numéro est connu, le code dans le résultat est celui de ce patient, et l'ordonnance prévue porte le même code.
5. Si tout va ensemble, il envoie l'ordonnance dans la même conversation. Sinon, il **n'envoie rien** et prévient le médecin.

**Ce n'est pas une IA qui décide** : un modèle pourrait se tromper de destinataire. Le robot compare des codes, comme un cadenas et sa clé.

## Les cas gérés (testés)

| Situation | Résultat |
|---|---|
| Résultat P01 envoyé par le patient P01 | L'ordonnance P01 est envoyée |
| Résultat P02 envoyé depuis le numéro de P01 | Rien n'est envoyé, le médecin est prévenu |
| Numéro inconnu | Rien n'est envoyé, alerte |
| PDF illisible ou sans code patient | Rien n'est envoyé, alerte |
| L'ordonnance configurée est celle d'un autre patient | Rien n'est envoyé, alerte |
| Aucune ordonnance autorisée | Rien n'est envoyé, alerte |
| Même message reçu deux fois | Un seul traitement |
| Même résultat renvoyé plus tard | Pas de deuxième ordonnance |
| WhatsApp refuse l'envoi | Un nouvel essai est permis |
| Résultat de l'envoi incertain (délai dépassé) | On ne renvoie pas, alerte |

## Ce que le médecin change sans toucher au code

| Ce qu'il change | Où |
|---|---|
| Son numéro pour les alertes | `medecin/config.json`, champ `doctor_alert_number` |
| Ses patients (numéro, code, ordonnance) | `medecin/config.json`, champ `patients` |
| Les ordonnances PDF | dossier `medecin/ordonnances/` |
| Le numéro WhatsApp du robot | `PHONE_NUMBER_ID` dans `.env` |

Les numéros écrits dans ce dépôt sont **faux**. Les PDF fournis n'ont pas de nom de patient, seulement un code : j'ai donc écrit « ce numéro de téléphone = ce code » dans `config.json`.

---

# Les essayer

Il faut Python 3.12. Pour WhatsApp, il faut un compte développeur Meta (WhatsApp Cloud API) et, pour le robot 1, une clé Gemini ([Google AI Studio](https://aistudio.google.com/app/apikey)). Commandes pour Windows.

## 1. Installer et vérifier (commandes testées)

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q
```

On doit voir tous les contrôles réussir. Ils n'ont besoin ni de WhatsApp ni de Gemini.

## 2. Remplir `.env`

```
copy .env.example .env
```

Écrire chaque valeur collée au `=`, sans espaces ni guillemets :

| Variable | Où la trouver |
|---|---|
| `WHATSAPP_TOKEN` | Meta, « API Setup » (jeton temporaire) |
| `PHONE_NUMBER_ID` | Meta, « API Setup » : c'est le numéro WhatsApp du robot |
| `APP_SECRET` | Meta, Paramètres de l'application, Général (32 caractères) |
| `VERIFY_TOKEN` | Un mot de passe que vous inventez |
| `GEMINI_API_KEY` | Google AI Studio |
| `GEMINI_MODEL` | Nom du modèle, par défaut `gemini-3.5-flash` |

Le fichier `.env` n'est jamais publié.

## 3. Essayer le robot 1 dans le terminal (commande testée)

Avec la vraie IA, sans WhatsApp, base en mémoire remise à zéro à chaque lancement :

```
.venv\Scripts\python essai_agent.py
```

## 4. Allumer un robot sur WhatsApp

Je n'ai **qu'un numéro de test**, donc **un seul robot à la fois**.

```
.venv\Scripts\python -m uvicorn medecin.app:app --env-file .env --port 8000
```
(ou `piolet.app:app` pour le robot 1), puis dans un autre terminal :
```
cloudflared tunnel --url http://localhost:8000
```

1. Chez Meta, écrire l'adresse du tunnel suivie de `/webhook`, le même `VERIFY_TOKEN`, et s'abonner à `messages`.
2. Une seule fois : `.venv\Scripts\python abonner.py`.
3. **Robot 2** : mettre son numéro dans `medecin/config.json`, puis envoyer `tests/fixtures/bilan-P01.pdf` au numéro de test.
4. **Robot 1** : écrire au numéro de test « Il me faut sept mètres carrés de plaques standard ». Le stock est gardé dans `piolet/piolet.db` : supprimer ce fichier pour repartir de zéro.

---

# Ce que j'ai vraiment vérifié

## Contrôles automatiques

`python -m pytest -q` : **[À CONFIRMER : 54]** contrôles réussis, sur ma machine et sur GitHub.

| Partie | Fichier de tests |
|---|---|
| Robot 1 : calcul des plaques et des prix | `tests/test_piolet_devis.py` |
| Robot 1 : devis, validation, stock | `tests/test_piolet_commandes.py` |
| Robot 1 : l'IA et ses garde-fous (avec un faux modèle) | `tests/test_piolet_agent.py` |
| Robot 1 : réception, vocal, signature, doublons | `tests/test_piolet_whatsapp.py` |
| Robot 2 : décisions et anti-doublons | `tests/test_medecin.py` |

## Essais pour de vrai sur WhatsApp (numéro de test de Meta, faux documents)

**Robot 2 :**

| J'ai envoyé | Ce qui s'est passé |
|---|---|
| Le résultat de P01 | J'ai reçu l'ordonnance de P01 |
| Le résultat de P02 depuis le numéro de P01 | Rien n'est parti : le robot a dit stop |
| **[À CONFIRMER] Le résultat de P01 une deuxième fois** | **[Rien n'est reparti]** |

**Robot 1 : [À CONFIRMER, remplir seulement ce qui a été observé]**

| J'ai écrit | Ce qui s'est passé |
|---|---|
| **[Il me faut sept mètres carrés de plaques standard]** | **[Devis 1 à 27,60 €]** |
| **[Non, finalement cinq plaques hydrofuges grand format]** | **[Devis 2 à 74,00 €, qui remplace le devis 1]** |
| **[Je valide le devis 2]** | **[Votre commande est confirmée !]** |
| **[cinq plaques hydrofuges]** | **[Une question, pas de devis]** |
| **[Une note vocale]** | **[Un devis, comme avec le texte]** |

Les parties non listées ici n'ont pas été essayées sur WhatsApp.

## Ce que je propose, mais que je n'ai pas essayé

- Mettre les robots sur Google Cloud avec Terraform, et le déploiement automatique (étape `deploy`).
- Reprendre un message interrompu par une panne.

---

# Le plan pour Google Cloud (Terraform)

Fichier `infra/main.tf`. **Proposé, jamais appliqué** : aucun `terraform apply` n'a été lancé.

Il décrit :

- trois **réglages** : le projet, la région et l'image ;
- une **identité** pour le robot (compte de service), comme un badge d'employé qui n'ouvre que les portes utiles ;
- un **service Cloud Run** relié à cette identité ;
- un **coffre-fort** (Secret Manager) pour le jeton WhatsApp et la clé de signature, lisible seulement par cette identité ;
- un accès public au webhook, car Meta doit pouvoir l'appeler. Il est protégé par la signature vérifiée dans le code.

Les autres ressources sont décrites en commentaires :

| Ressource | Son rôle | Elle dépend de |
|---|---|---|
| Artifact Registry | Stocker l'image Docker | Le pipeline qui la pousse |
| Firestore ou Cloud SQL | Garder messages traités, devis, stock, ordonnances envoyées | Le droit d'accès de l'identité |
| Cloud Storage | Stocker les ordonnances PDF | L'identité, en lecture seule |
| Cloud Logging et Monitoring | Journaux et alertes, sans données de santé | Le service Cloud Run |
| Workload Identity Federation | Déployer depuis GitHub sans clé secrète | Le dépôt GitHub et un compte de déploiement |
| Second service Cloud Run (robot 1) | Séparer commandes et données médicales | Son identité et sa base à lui |

**Point important :** la petite base de données actuelle (SQLite) est un fichier local, effacé quand Cloud Run redémarre. En production, il faudrait une base durable.

---

# Le gardien automatique (CI/CD)

Fichier `.github/workflows/ci.yml` (GitHub Actions). **Testé : les deux tâches sont vertes sur GitHub.**

| Élément | Détail |
|---|---|
| Quand il se lance | À chaque envoi de code sur `main`, et à chaque pull request |
| Tâche `test` | Installe Python 3.12 et les dépendances, puis lance `python -m pytest -q`. **Si un seul contrôle échoue, tout s'arrête.** |
| Tâche `docker-build` | Dépend de `test` : elle ne se lance que si les contrôles ont réussi. Elle emballe les robots dans une boîte (image Docker) |

Le `Dockerfile` emballe les deux robots. On choisit lequel lancer avec la variable `APP_MODULE` (`medecin.app:app` par défaut, ou `piolet.app:app`).

## Étape proposée, non activée : `deploy`

Elle enverrait la boîte sur Google Cloud, seulement sur `main` et seulement si tout est vert. Elle demande un projet Google Cloud, que je n'ai pas configuré.

```yaml
  deploy:
    needs: docker-build
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    permissions: { contents: read, id-token: write }
    steps:
      - uses: actions/checkout@v4
      - uses: google-github-actions/auth@v2
        with:
          workload_identity_provider: ${{ vars.WIF_PROVIDER }}
          service_account: ${{ vars.DEPLOY_SA }}
      - uses: google-github-actions/deploy-cloudrun@v2
        with:
          service: medecin-ordonnances
          region: europe-west1
          image: ${{ vars.IMAGE }}:${{ github.sha }}
```

---

# Ce qui n'est pas parfait

- WhatsApp peut refuser de prévenir le médecin s'il ne lui a pas écrit depuis plus de 24 heures.
- L'adresse gratuite du tunnel change à chaque redémarrage : c'est pour la démonstration seulement.
- Le jeton de test de Meta expire : il faut en demander un nouveau.
- Les deux robots partagent un seul numéro de test, donc ne tournent pas en même temps.
- SQLite n'est pas adaptée à la production (voir Terraform).
- Un message interrompu en pleine panne n'est pas repris automatiquement.
- Robot 1 : un client est reconnu par son numéro, sans authentification supplémentaire.
- Robot 1 : l'IA peut mal comprendre une phrase. Le pire cas est une question inutile ou un devis à corriger : **jamais une commande réservée sans la phrase de confirmation**.
- Robot 1 : une note vocale est elle aussi lue par l'IA. Un message piégé pourrait tenter de la tromper, mais les garde-fous du code l'empêchent de réserver du stock sans confirmation explicite.