import paramiko
import yaml
import click
import logging
import os
from jinja2 import Template

# Gestion des logs
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# Exécute une seule tâche et retourne True en cas de succès, False sinon.
def run_task(client, server, task):
    module = task["module"]
    params = task["params"]

    # uniformiser le sudo
    def exec_sudo(cmd):
        # 1. Prioriser 'sudo_password'
        sudo_pass = server.get("sudo_password")
        # 2. Sinon, utiliser le mot de passe de connexion
        if not sudo_pass:
            sudo_pass = server.get("password")
        
        # 3. Si aucun n'est dispo, on ne peut pas sudo
        if not sudo_pass:
            logging.error(f"[{server['host']}] ❌ 'sudo' est requis mais 'sudo_password' (ou 'password' de secours) n'est pas fourni.")
            return 1, "", "Pas de mot de passe sudo fourni"
            
        stdin, stdout, stderr = client.exec_command(f"sudo -S -p '' {cmd}", get_pty=True)
        stdin.write(sudo_pass + "\n")  # ecrit le mot de passe sudo
        stdin.flush()
        out = stdout.read().decode()
        err = stderr.read().decode()
        exit_status = stdout.channel.recv_exit_status() # output command
        return exit_status, out, err

    if module == "command":
        cmd = params["cmd"]
        # si la commande commence par sudo, utiliser exec_sudo
        if cmd.strip().startswith("sudo"):
            exit_status, out, err = exec_sudo(cmd.replace("sudo ", "", 1))
        else:
            stdin, stdout, stderr = client.exec_command(cmd, get_pty=True)
            out = stdout.read().decode()
            err = stderr.read().decode()
            exit_status = stdout.channel.recv_exit_status()

        logging.info(f"[{server['host']}] STDOUT: {out.strip()}")
        if err:
            logging.error(f"[{server['host']}] STDERR: {err.strip()}")

        if exit_status == 0:
            # Formatage selon la consigne
            logging.info(f"[{server['host']}] ✅ Commande personnalisée exécutée : {cmd}")
            return True
        else:
            logging.error(f"[{server['host']}] ❌ Échec de la commande avec exit_status={exit_status}")
            return False

    elif module == "apt":
        pkg = params["name"]
        state = params.get("state", "present")

        if state == "present":
            # 1. update
            exit_status, out, err = exec_sudo("apt-get update -y")
            logging.info(f"[{server['host']}] STDOUT update:\n{out.strip()}")
            if err:
                logging.error(f"[{server['host']}] STDERR update:\n{err.strip()}")
            # 2. install
            exit_status, out, err = exec_sudo(f"apt-get install -y {pkg}")
            status_text = "installé"
        else: # state == "absent"
            exit_status, out, err = exec_sudo(f"apt-get remove -y {pkg}")
            status_text = "supprimé"

        # log installation
        logging.info(f"[{server['host']}] STDOUT install:\n{out.strip()}")
        if err:
            logging.error(f"[{server['host']}] STDERR install:\n{err.strip()}")

        if exit_status == 0:
            # Formatage selon la consigne
            logging.info(f"[{server['host']}] ✅ Paquet '{pkg}' {status_text}")
            return True
        else:
            logging.error(f"[{server['host']}] ❌ Erreur installation {pkg}")
            return False

    elif module == "service":
        name = params["name"]
        state = params.get("state", "started") # state = started, stopped, restarted...

        # Map le 'state' à une commande systemctl
        state_cmd_map = {
            "started": "start",
            "stopped": "stop",
            "restarted": "restart",
            "reloaded": "reload",
            "enabled": "enable",
            "disabled": "disable",
        }
        # Map le 'state' à un texte de succès en français
        state_text_map = {
            "started": "démarré",
            "stopped": "arrêté",
            "restarted": "redémarré",
            "reloaded": "rechargé",
            "enabled": "activé",
            "disabled": "désactivé",
        }
        
        state_cmd = state_cmd_map.get(state, state) # Tombe sur 'start'
        status_text = state_text_map.get(state, state) # Tombe sur 'démarré'

        cmd = f"systemctl {state_cmd} {name}"
        exit_status, out, err = exec_sudo(cmd)

        logging.info(f"[{server['host']}] STDOUT:\n{out.strip()}")
        logging.error(f"[{server['host']}] STDERR:\n{err.strip()}") if err else None

        if exit_status == 0:
            # Formatage selon la consigne
            logging.info(f"[{server['host']}] ✅ Service '{name}' {status_text}")
            return True
        else:
            logging.error(f"[{server['host']}] ❌ Erreur service {name}, exit_status={exit_status}")
            return False

    elif module == "copy":
        src = params["src"]
        dest = params["dest"]
        sftp = client.open_sftp()
        sftp.put(src, dest)
        sftp.close()
        # Formatage selon la consigne
        logging.info(f"[{server['host']}] ✅ Fichier {src} copié vers {dest}")
        return True # sftp.put lève une exception en cas d'échec

    elif module == "template":
        src = params["src"]
        dest = params["dest"]
        variables = params.get("variables", {})

        with open(src) as f:
            content = f.read()
        rendered = Template(content).render(**variables)

        sftp = client.open_sftp()
        with sftp.file(dest, "w") as f:
            f.write(rendered)
        sftp.close()

        # Formatage des variables pour le log
        vars_str = ", ".join(f"{k}={v}" for k, v in variables.items())
        if not vars_str:
            vars_str = "(aucune)"
            
        # Formatage selon la consigne
        logging.info(f"[{server['host']}] ✅ Template {src} appliqué avec les variables : {vars_str}")
        return True # sftp.file lève une exception en cas d'échec

    elif module == "sysctl":
        param = params["name"]
        value = params["value"]
        cmd = f"sysctl -w {param}={value}"
        exit_status, out, err = exec_sudo(cmd)

        if exit_status == 0:
            # Formatage selon la consigne
            logging.info(f"[{server['host']}] ✅ Paramètre système '{param}' = {value} (non permanent)")
            return True
        else:
            logging.error(f"[{server['host']}] ❌ Erreur sysctl {param}:\n{err}")
            return False

    # Si le module n'est pas reconnu
    logging.warning(f"[{server['host']}] ⚠️ Module '{module}' non reconnu.")
    return False

@click.command()
@click.option("-f", "--file", required=True, help="Fichier de tâches YAML")
@click.option("-i", "--inventory", required=True, help="Fichier d’inventaire YAML")
def main(file, inventory):
    with open(file) as f:
        tasks = yaml.safe_load(f)["tasks"]
    with open(inventory) as f:
        servers = yaml.safe_load(f)["servers"]

    for name, server in servers.items():
        logging.info(f"Connexion à {name} ({server['host']}:{server['port']})")
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        # Début de la logique de connexion (mdp ou clé)
        try:
            connect_kwargs = {
                "hostname": server["host"],
                "port": server["port"],
                "username": server["username"],
            }
            
            if "password" in server:
                connect_kwargs["password"] = server["password"]
            elif "key_filename" in server:
                key_path = os.path.expanduser(server["key_filename"])
                connect_kwargs["key_filename"] = key_path
                if "key_password" in server:
                    connect_kwargs["passphrase"] = server["key_password"]
            else:
                logging.error(f"[{server['host']}] ❌ Erreur: Ni 'password' ni 'key_filename' n'est défini pour {name}.")
                continue # Passe au serveur suivant

            client.connect(**connect_kwargs)
        
        except Exception as e:
            logging.error(f"[{server['host']}] ❌ Échec de la connexion: {e}")
            continue # Passe au serveur suivant
        # Fin de la logique de connexion

        # Début: Logique de comptage des tâches
        successful_tasks = 0
        total_tasks = len(tasks)

        try:
            for task in tasks:  
                logging.info(f"[{server['host']}] ▶️ Tâche en cours : {task['name']}")
                task_success = False # Par défaut, la tâche échoue
                try:
                    # run_task retourne True/False
                    task_success = run_task(client, server, task) 
                except Exception as e:
                    # Attrape les erreurs non gérées (ex: sftp 'file not found')
                    logging.error(f"[{server['host']}] ❌ Erreur pour la tâche {task['name']}: {e}")
                    task_success = False
                
                if task_success:
                    successful_tasks += 1

        finally:
            client.close()
            logging.info(f"Fin de traitement pour {name}")

        # Affichage du résumé
        summary_icon = "✔️" if successful_tasks == total_tasks else "⚠️"
        summary_message = f"{summary_icon} {name} : {successful_tasks} tâches réussies / {total_tasks}"
        
        print("\nRésumé :")
        print(summary_message)
        print() # Ajoute un saut de ligne avant le prochain serveur
        

if __name__ == "__main__":
    main()