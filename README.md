# Exercice 2 : le robot qui envoie les ordonnances

## L'histoire

Imagine un médecin qui a un téléphone avec WhatsApp.
Ses patients lui envoient leurs **résultats d'analyses** (un papier en PDF).
Le médecin veut leur renvoyer leur **ordonnance** (un autre papier en PDF).

Faire ça à la main prend du temps. J'ai donc construit **un petit robot** qui le fait tout seul.

## Ce que fait le robot

1. Un patient envoie son résultat d'analyse sur WhatsApp.
2. Le robot regarde **qui l'a envoyé** (son numéro de téléphone).
3. Le robot lit le PDF et trouve le **code du patient** (par exemple P01).
4. Le robot vérifie que tout va ensemble :
   - le numéro de téléphone est connu,
   - le code dans le résultat est le bon,
   - l'ordonnance prévue porte le même code.
5. Si tout va ensemble, il envoie l'ordonnance.
6. Si quelque chose ne va pas, il **n'envoie rien** et il prévient le médecin.

## Pourquoi le robot est prudent

Un papier médical ne doit **jamais** arriver à la mauvaise personne.
C'est comme un facteur qui doit être sûr de mettre la lettre dans la bonne boîte.

- Le robot ne devine jamais. Il compare des codes, comme un cadenas avec sa clé.
- Il n'envoie **jamais deux fois** la même ordonnance à la même personne.
- Si un même message arrive deux fois, il ne le traite qu'une fois.

## Où trouver quoi

| Ce que c'est | Où c'est |
|---|---|
| La porte d'entrée : le robot reçoit les messages | `medecin/app.py` |
| Le cerveau : les règles pour décider | `medecin/logic.py` |
| Le facteur : il parle avec WhatsApp | `common/whatsapp.py` |
| La liste des patients | `medecin/config.json` |
| Les ordonnances autorisées | `medecin/ordonnances/` |
| Les contrôles automatiques et les PDF d'essai | `tests/` |

## Ce que le médecin peut changer sans toucher au code

- **La liste des patients** et **son numéro** : dans `medecin/config.json`.
- **Les ordonnances** : il remplace les PDF dans `medecin/ordonnances/`.
- **Le numéro WhatsApp du robot** et les mots de passe : dans le fichier `.env`.

Le fichier `.env` reste secret : il n'est jamais mis sur GitHub.
Les numéros de téléphone écrits dans ce dépôt sont **faux**, pour protéger la vie privée.

## Comment l'essayer

Il faut Python et un compte développeur Meta (WhatsApp Cloud API).

1. Installer le robot :
```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```
2. Ouvrir `.env` et écrire les 4 valeurs secrètes : `WHATSAPP_TOKEN`, `PHONE_NUMBER_ID`, `APP_SECRET`, `VERIFY_TOKEN`.
3. Mettre votre numéro dans `medecin/config.json` (par exemple `2126...`, sans le `+`).
4. Lancer les contrôles automatiques :
```
.venv\Scripts\python -m pytest -q
```
5. Allumer le robot :
```
.venv\Scripts\python -m uvicorn medecin.app:app --env-file .env --port 8000
```
6. Dans un autre terminal, lui donner une adresse sur Internet :
```
cloudflared tunnel --url http://localhost:8000
```
7. Chez Meta, écrire cette adresse suivie de `/webhook`, le même `VERIFY_TOKEN`, et s'abonner à `messages`.
8. Une seule fois : `.venv\Scripts\python abonner.py`
9. Envoyer `tests/fixtures/bilan-P01.pdf` au numéro de test WhatsApp.

## Ce que j'ai vraiment vérifié

**Les contrôles automatiques** : j'ai lancé `python -m pytest -q`. Les **7 contrôles** ont réussi.

**Des essais pour de vrai sur WhatsApp** (numéro de test de Meta, faux documents) :

| J'ai envoyé | Ce qui s'est passé |
|---|---|
| Le résultat de P01 | J'ai reçu l'ordonnance de P01 |
| Le résultat de P02 depuis le numéro de P01 | Rien n'est parti : le robot a dit stop |

## Ce que je propose, mais que je n'ai pas essayé

- Mettre le robot sur Google Cloud avec Terraform.
- Un pipeline CI/CD pour tester le code automatiquement à chaque modification.
- Reprendre un message qui s'est arrêté à cause d'une panne.

## Ce qui n'est pas parfait

- WhatsApp peut refuser de prévenir le médecin s'il ne lui a pas écrit depuis plus de 24 heures.
- L'adresse Internet gratuite du robot change à chaque redémarrage : c'est seulement pour la démonstration.
- Le jeton de test expire au bout d'un moment : il faut en demander un nouveau.
- Les PDF donnés n'ont pas de nom de patient, seulement un code comme P01. J'ai donc écrit « ce numéro de téléphone = ce code » dans `config.json`.


## Infrastructure et CI/CD

### Terraform (`infra/main.tf`) : proposé, jamais appliqué
Esquisse pour Google Cloud : un service Cloud Run relié à son compte de service, des secrets dans Secret Manager, et l'image, le projet et la région en variables. Les autres ressources (base de données, stockage, journaux, déploiement sans clé) sont décrites en commentaires avec leur rôle et leurs dépendances.

### Pipeline GitHub Actions (`.github/workflows/ci.yml`)
- **Déclencheurs** : envoi sur `main` et pull request.
- **Tâche `test`** : installe les dépendances, lance `python -m pytest -q`. Si un test échoue, tout s'arrête.
- **Tâche `docker-build`** : dépend de `test`, construit l'image du `Dockerfile`.
- Testé : les tests (en local). Proposé : le résultat sur GitHub Actions à vérifier dans l'onglet Actions.

### Déploiement : proposé, non activé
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
Ce déploiement s'arrête si les tests ou la construction échouent. Il exige un projet Google Cloud, qui n'est pas configuré ici.