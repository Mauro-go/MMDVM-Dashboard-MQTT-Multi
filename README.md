# MMDVM Dashboard MQTT Multi

<img width="1920" height="1080" alt="MMDVM Dashboard MQTT Multi" src="https://github.com/user-attachments/assets/406f3872-0afe-47c6-a893-085d76e40e73" />

**Dashboard v0.2.0 · MQTT Agent v0.3.0-rc1**

[Italiano](#italiano) · [English](#english) · [Agent](agent/README.md) · [Releases](https://github.com/Mauro-go/MMDVM-Dashboard-MQTT-Multi/releases) · [Agent ZIP](MMDVM-MQTT-Agent.zip)

Dashboard web per ripetitori radioamatoriali MMDVMHost, con raccolta eventi MQTT, telemetria, amministrazione Multi e notifiche Telegram opzionali.

Web dashboard for MMDVMHost amateur-radio repeaters, with MQTT event collection, telemetry, multi-node administration and optional Telegram notifications.

## Italiano

### Funzionalità

- Ultime trasmissioni e attività radio DMR, D-Star, YSF, M17, P25, NXDN e FM.
- Nominativi e informazioni RadioID, database DMR e NXDN aggiornati settimanalmente.
- Monitoraggio modalità operative, servizi, telemetria e reflector; raccolta log MQTT con filtro dei messaggi ripetitivi di status.
- Gestione TalkGroup statici BrandMeister tramite API, pannelli TS1 e TS2.
- Controlli radio MQTT opzionali, gestione autorizzata dei servizi e riavvio opzionale tramite Agent. Nessun terminale remoto incluso.
- Selettore ripetitore, lingua IT/EN, pannello Admin e Telegram opzionale.

### Architettura Multi

```mermaid
flowchart LR
  R[MMDVMHost e gateway] -->|Eventi radio| B[Broker MQTT]
  A[Agent sul ponte] -->|Telemetria| B
  B --> C[Collector Multi]
  C --> D[Dashboard e Admin]
  D -->|Comandi opzionali| B
  B --> A
  A -->|Comandi radio autorizzati| R
```

Il broker può essere condiviso oppure separato per i diversi flussi. Il nodo principale usa `/` e `/api/admin/`; i nodi aggiuntivi usano percorsi come `/n0call/` e `/n0call/api/admin/`. La gestione centrale è `/admin/multi/`. Configurazioni, eventi SQLite, credenziali e sessioni sono separati per nodo. Usare topic eventi esatti e prefissi Agent distinti, senza wildcard o sovrapposizioni. I prefissi sono sensibili alle maiuscole. Il collector elimina gli eventi precedenti alla mezzanotte Europe/Rome; la pulizia è eseguita all'avvio e giornalmente. I log radio sono separati per nodo.

### Novità e collaudo

Installer Dashboard e Agent riprogettati, documentazione aggiornata, monitor M17/NXDN, traduzioni e rimozione del terminale remoto. Installazione pulita verificata su due LXC Debian 13, connessione MQTT, telemetria e QSO simulati per tutte le sette modalità verificati. La migrazione dalla versione precedente, il rollback reale e i comandi RF della nuova distribuzione non sono stati ricollaudati integralmente. Non abilitare aggiornamenti automatici senza un backup e una verifica di compatibilità.

### Scaricare il repository

```bash
apt-get update
apt-get install -y git
git clone -b main https://github.com/Mauro-go/MMDVM-Dashboard-MQTT-Multi.git /opt/MMDVM-Dashboard-MQTT-Multi
cd /opt/MMDVM-Dashboard-MQTT-Multi
```

### Prima installazione

Usare una VM o LXC pulito con snapshot, orologio sincronizzato, DNS, accesso APT e porta 8090 locale libera. Se si usa lo ZIP, estrarlo in una directory distinta dalla destinazione di installazione. Da root, nella cartella estratta, eseguire i comandi seguenti. Node.js è opzionale per controllare anche il JavaScript.

```bash
apt-get update
apt-get install -y python3 iproute2
python3 verify.py
bash install-multi.sh --check
bash install-multi.sh --install it
```

Il controllo preliminare rifiuta una precedente installazione. Non cancellarne i dati. Il comando di installazione modifica pacchetti, crea un utente di servizio, installa in /opt/mmdvm-dashboard-multi e configura systemd dopo la conferma INSTALLA. Alcuni messaggi rimangono in italiano anche con en.

1. Inserire nominativo e Node ID. Copiare esattamente il prefisso da agent.json. Per esempio, con Node ID N0CALL usare mmdvm/N0CALL/agent/v1 se coincide con quello configurato.
2. Sul ponte verificare il percorso con `systemctl show mmdvmhost -p ExecStart`. Salvare una copia dell'INI. Nel ramo MMDVM-Host provato, [MQTT] Name=mmdvm/N0CALL produce il topic eventi mmdvm/N0CALL/json. Verificare maiuscole, Host, Port, Auth, Username, Password e Keepalive. Per i log verificare [Log] MQTTLevel=1. Non sostituire i parametri radio. Consultare MMDVM.ini.example e README dell'Agent per i gateway e le differenze fra versioni.
3. Per la sola telemetria lasciare i comandi disabilitati. Per il controllo radio verificare prima [Remote Control] Enable=1 nella versione compatibile, control_enabled e mmdvm-broker.json sul ponte. Abilitare consapevolmente il controllo anche sulla Dashboard. Evitare prove di trasmissione durante il collaudo.
4. Per ponti remoti scegliere un broker raggiungibile da entrambe le sedi, preferibilmente con TLS e certificato valido. Inserire solo il nome host, poi porta e credenziali dedicate. Limitare i permessi MQTT ai topic necessari. Il nuovo Mosquitto locale ascolta solo su 127.0.0.1:1883. Non è raggiungibile dai ponti esterni. Con broker separati impostare il secondo in Admin → MQTT. Il broker eventi deve ricevere i messaggi di MMDVMHost.
5. Con Apache usare un nome HTTPS dedicato. Il certificato iniziale è autofirmato. Verificarlo e sostituirlo prima della pubblicazione. Con proxy esterno sullo stesso host inoltrare / a http://127.0.0.1:8090/ conservando Host e HTTPS lato client. Se il proxy è su un'altra macchina serve un collegamento protetto verso il server locale.
6. Leggere in privato `cat /var/lib/mmdvm-dashboard-multi/setup-token`. Aprire /api/admin/ via HTTPS, usare il token una volta e creare l'amministratore. Personalizzare stazione, immagini, collegamenti e lingua. Configurare Telegram solo se necessario.
7. Da /admin/multi/ aggiungere un secondo ponte con nominativo, Node ID, topic, prefisso e credenziali Admin indipendenti. Verificare separazione delle ultime trasmissioni, stato Agent e pagina INFO su entrambi. Usare il selettore IT/EN. La pagina Gestione Multi contiene ancora testi italiani.

### Verifiche e manutenzione

```bash
systemctl status mmdvm-dashboard-multi mmdvm-multi-collector mmdvm-multi-telegram --no-pager
curl -fsS http://127.0.0.1:8090/api/multi/nodes
journalctl -u mmdvm-dashboard-multi -u mmdvm-multi-collector -n 50 --no-pager
systemctl list-timers 'mmdvm-*'
systemctl start mmdvm-dmr-ids-update@mmdvm-dashboard-multi.service
systemctl start mmdvm-nxdn-ids-update@mmdvm-dashboard-multi.service
```

I database si aggiornano settimanalmente. Se i nominativi mancano controllare il journal delle due unità. Se manca traffico verificare broker, ACL, TLS e topic effettivo. Se Admin rifiuta il login verificare HTTPS, Host e cookie.

### Aggiornamenti e ripristino

Questa versione è stata collaudata per per una nuova installazione. Non eseguire l'installer sopra 0.1.4. Il timer mmdvm-multi-update.timer resta disattivato. L'origine ammessa è indicata in UPDATE_REPOSITORY. Prima di attivare il worker occorre pubblicare e collaudare una release compatibile, inclusi backup e ripristino. Il controllo versione Agent non installa software sul ponte.

Prima di qualsiasi prova di aggiornamento creare uno snapshot coerente a VM spenta. Conservare separatamente e in modo protetto config, data (incluso multi), /var/lib/mmdvm-dashboard-multi, unità systemd e configurazioni Apache e Mosquitto. Contengono segreti. Se il test fallisce spegnere la VM di prova, ripristinare lo snapshot e ripetere i controlli sopra. Evitare due istanze connesse agli stessi topic di comando.

### Installazione Agent

Sul ripetitore, come root, scaricare il pacchetto in una directory vuota:

```bash
apt-get install -y wget unzip
mkdir -p /root/mmdvm-agent-installer
cd /root/mmdvm-agent-installer
wget -O MMDVM-MQTT-Agent.zip https://github.com/Mauro-go/MMDVM-Dashboard-MQTT-Multi/releases/download/v0.2.0/MMDVM-MQTT-Agent.zip
unzip MMDVM-MQTT-Agent.zip
bash install.sh
```

In alternativa usare `agent/` nel repository completo. Per tutti i parametri, i gateway, i topic, la sicurezza e il rollback consultare la [guida Agent](agent/README.md).

## English

### Features and architecture

- Last Heard and live activity for DMR, D-Star, YSF, M17, P25, NXDN and FM.
- RadioID lookup, weekly DMR/NXDN database updates, operating modes, gateway and reflector monitoring, service status and telemetry.
- BrandMeister static TalkGroup management through its API, separate TS1/TS2 panels.
- Optional MQTT radio controls, authorized service management and optional reboot; no remote shell.
- Repeater selector, IT/EN language selection, Admin and optional Telegram notifications.

The primary node uses `/` and `/api/admin/`. Additional nodes use paths such as `/n0call/` and `/n0call/api/admin/`. Central node management is at `/admin/multi/`. Each node has separate configuration, SQLite events, credentials and sessions. Use exact event topics and unique, non-overlapping, case-sensitive Agent prefixes. The collector removes events before midnight Europe/Rome at startup and daily. Radio logs are separated by node.

### Release and testing

Redesigned installers, improved M17/NXDN monitoring, translations and removal of the remote terminal. Fresh installation on two Debian 13 LXC containers, MQTT telemetry and simulated sessions for all seven modes were verified. Migration from earlier releases, live rollback and RF commands in this distribution have not been fully retested. Keep automatic application updates disabled until compatibility and recovery have been verified.

### Download and install

```bash
apt-get update
apt-get install -y git python3 iproute2
git clone -b main https://github.com/Mauro-go/MMDVM-Dashboard-MQTT-Multi.git /opt/MMDVM-Dashboard-MQTT-Multi
cd /opt/MMDVM-Dashboard-MQTT-Multi
python3 verify.py
bash install-multi.sh --check
bash install-multi.sh --install en
```

Use a clean dedicated Debian 13 VM or LXC, synchronized clock, DNS and APT access. Local port 8090 must be free. Node.js is optional for JavaScript checks. The installer refuses an existing installation; do not delete existing data. It installs into `/opt/mmdvm-dashboard-multi`, creates the service account and configures systemd after confirmation (`INSTALLA`). Some diagnostics and Multi labels remain Italian.

- Match the callsign, Agent node ID and prefix in agent.json. For [MQTT] Name=mmdvm/N0CALL use mmdvm/N0CALL/json as the event topic on the tested host build. Check the actual INI and Agent guide before changing anything. Leave radio controls off for monitoring.
- Use an accessible authenticated TLS broker for remote sites. The bundled local broker listens on loopback only. Configure a separate Agent broker in Admin if needed.
- Use HTTPS with a dedicated hostname. Replace the initial self-signed certificate. Existing external proxies on the same host must preserve Host and forward / to http://127.0.0.1:8090/. Read /var/lib/mmdvm-dashboard-multi/setup-token privately and activate /api/admin/. Add independent nodes at /admin/multi/ with unique topics and prefixes.
- Run the maintenance commands above. Check real activity, node isolation and language selection. ID databases refresh weekly. The application update timer is disabled pending a compatible tested release. Do not overwrite an existing deployment. Protect configuration, data, admin state and service files. Restore the offline snapshot if testing fails.

### Agent installation

Download the standalone [Agent ZIP](MMDVM-MQTT-Agent.zip), extract it into an empty private directory on the repeater and run `bash install.sh` as root. Alternatively use the `agent/` directory of the full repository. See the [complete bilingual Agent guide](agent/README.md) for MMDVMHost and gateway settings, MQTT topics, permissions, updates and rollback.

### Maintenance and security

Use the diagnostic commands in the Italian section above. Never publish MQTT passwords, Telegram tokens, admin secrets, private configuration, databases or logs. Use authenticated brokers with per-node ACLs and TLS on untrusted networks. Keep the backend private and use HTTPS. Back up configuration, data, admin state, Apache/Mosquitto settings and systemd units before any upgrade. The installer is not an in-place migration tool.

## Acknowledgements / Ringraziamenti

Un ringraziamento a **Mane (DC2MH)** per la preziosa collaborazione al progetto. / Special thanks to **Mane (DC2MH)** for his valuable collaboration.

**73 de IV3SCP**
