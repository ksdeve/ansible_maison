# 🧩 Ansible Maison – Orchestrateur Simplifié d’Instructions Distantes

## 📘 Description

Cet outil est un orchestrateur d'automatisation léger, conçu pour interpréter un fichier de tâches YAML et appliquer séquentiellement des actions sur un ou plusieurs serveurs distants en SSH. Il s'inspire des fonctionnalités de base d'Ansible et utilise paramiko pour les connexions.

---

## 🚀 Fonctionnalités principales

### 🔹 1. Chargement des fichiers YAML
- `todos.yaml` : liste des tâches à exécuter (ex. installer un paquet, copier un fichier, lancer un service).
- `inventory.yaml` : inventaire des serveurs (IP, port, identifiants SSH).

### 🔹 2. Connexion SSH
- Connexion via **nom d’utilisateur + mot de passe**.
- Gérée par la bibliothèque **Paramiko**.
- Exécution de commandes avec ou sans `sudo`.

### 🔹 3. Modules disponibles
| Module | Description |
|---------|--------------|
| `command` | Exécute une commande shell distante |
| `apt` | Installe ou supprime des paquets Debian |
| `service` | Démarre ou arrête un service système |
| `sysctl` | Modifie des paramètres du noyau |
| `copy` | Copie un fichier entre hôte et distant |
| `template` | Rend un fichier Jinja2 avec variables |

### 🔹 4. Journalisation
- Utilisation du module **logging**.
- Messages structurés :  
2025-07-03 10:30:21 - main - INFO - Connexion à webserver (192.168.1.10:22)
[webserver] ✅ Paquet 'nginx' installé
[webserver] ✅ Service 'nginx' démarré

markdown
Copier le code

### 🔹 5. CLI simple et intuitive
Le script s'exécute en ligne de commande et requiert deux fichiers : un inventaire et un fichier de tâches.

```bash
python execute_tasks.py -f todos.yaml -i inventory.yaml
```
`-f, --file` : Chemin vers le fichier YAML décrivant les tâches à exécuter.

`-i, --inventory` : Chemin vers le fichier YAML décrivant l'inventaire des serveurs.

## ⚙️ Installation
### 1️⃣ Cloner le projet
```bash
git clone <repo_url>
cd ansible_maison
```
### 2️⃣ Créer un environnement virtuel
```bash
python -m venv .venv
source .venv/bin/activate  # sous Windows : .venv\Scripts\activate
```
### 3️⃣ Installer les dépendances
```bash
pip install -r requirements.txt
```

## 📦 Dépendances principales
- paramiko – Connexion SSH

- pyyaml – Lecture de fichiers YAML

- click – Interface CLI

- jinja2 – Templates de configuration

- logging – Journalisation

Toutes listées dans requirements.txt.

# ansible_maison
