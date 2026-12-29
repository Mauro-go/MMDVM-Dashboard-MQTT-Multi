# MMDVM MQTT Agent · 0.3.0-rc1

[Italiano](#italiano) · [English](#english)

## Italiano

Pacchetto autonomo per il computer del ripetitore. Richiede MMDVMHost già funzionante, un broker raggiungibile e una Dashboard MQTT Multi configurata per il nodo. Il server web e il broker restano separati. Questa candidata è destinata al banco prova. Nessun collaudo RF o aggiornamento in produzione è stato eseguito.

### Prima di iniziare

Usare Debian o Raspberry Pi OS con systemd, Python 3 e apt. Lavorare come root da una directory di estrazione privata, esterna a /opt/mmdvm-agent. Usare un nodo di prova distinto e topic isolati. Evitare due Agent con lo stesso identificativo sullo stesso broker. Verificare che l'orologio sia sincronizzato per la scadenza dei comandi.

1. Annotare dalla Dashboard il Node ID, il prefisso Agent e il broker di telemetria. Rispettare maiuscole e minuscole. Il nome radio può differire dal Node ID.
2. Identificare il file effettivo con `systemctl show mmdvmhost -p ExecStart`. Il programma propone il percorso rilevato. Verificarlo soprattutto se esistono più istanze. Conservare una copia privata dell'INI.
3. Leggere la tabella dei topic più sotto. Limitare le ACL al singolo nodo. Per connessioni esterne usare TLS con verifica del certificato. Tenere eventuali broker in chiaro su rete protetta. Separare le credenziali amministrative da quelle radio.
4. Adattare solo le chiavi pertinenti di [MMDVM.ini.example](MMDVM.ini.example) nel file in uso. Non sostituire l'intero INI. Le sezioni General, Modem, frequenze, livelli e tarature restano quelle del ponte.

### Collegamento a MMDVMHost e gateway

- Nel ramo MMDVM-Host verificato, [MQTT] usa Host, Port, Auth, Username, Password, Keepalive e Name. Con Auth=1 impostare credenziali reali locali. Name è la base completa dei topic. Il valore di esempio è mmdvm/N0CALL. [Log] MQTTLevel=1 abilita i log dettagliati e può aumentare il traffico.
- Abilitare [Remote Control] Enable=1 solo se occorrono status e comandi di MMDVMHost. La telemetria Agent funziona anche con il controllo radio disattivato. Dopo eventuali modifiche all'INI, programmare il riavvio del solo servizio interessato a ponte libero. L'installer non modifica INI, servizi radio, timer o Mosquitto.
- Mettere gli INI dei gateway accanto all'INI principale per il rilevamento automatico. DMRGateway.ini fornisce [Info] Power e Height e le reti [DMR Network n] con Enabled e Name. DMR, YSF, D-Star e APRS utilizzano il journal delle corrispondenti unità. Uno stato storico può risultare non verificato dopo 300 secondi.
- M17Gateway.ini richiede [Remote Commands] Enable=1 e Port corrispondente al listener UDP locale (predefinita 6076). Il monitor interroga status e host su loopback. Non esporre la porta all'esterno.
- NXDNGateway.ini usa [MQTT] Address, Port, Name, Auth e le eventuali credenziali. Il monitor riceve json e response. Con [Remote Commands] Enable=1 richiede status al massimo ogni 30 secondi. Questo client usa MQTT in chiaro, da confinare a una rete protetta. Verificare la sintassi della propria versione prima di abilitare queste opzioni.

### Nuova installazione

Estrarre l'archivio in una directory vuota. Eseguire i comandi seguenti solo sulla macchina di prova.

```bash
cd agent
bash install.sh
```

La procedura propone italiano o inglese. Confermare il percorso, Node ID, prefisso e intervallo (10 secondi, minimo 5). Scegliere separatamente i controlli. Tutti sono disattivati come impostazione iniziale. Inserire i broker richiesti, verificare il riepilogo e confermare. La procedura installa python3-paho-mqtt, python3-psutil e ca-certificates, crea i file JSON con permessi privati e abilita mmdvm-agent.service. Se l'installazione iniziale si interrompe, ispezionare i residui in /opt/mmdvm-agent e /var/lib/mmdvm-agent prima di riprovare. I pacchetti apt installati rimangono nel sistema.

| File in /opt/mmdvm-agent | Utilizzo |
|---|---|
| agent.json | Identità, intervallo, percorsi e autorizzazioni |
| broker.json | Telemetria Dashboard e trasporto delle richieste radio |
| mmdvm-broker.json | Solo con control_enabled, connessione verso MMDVMHost |
| system-broker.json | Solo con system_control_enabled, TLS e autenticazione obbligatori |

I file JSON di esempio sono modelli. Inserire i dati effettivi solo nell'installazione privata. Con CA privata indicare ca_file con percorso assoluto leggibile, ad esempio in /etc/ssl/certs. Il servizio non accede alle home. Conservare i JSON con proprietario root e permessi 0600. Il servizio opera come root per leggere INI e journal e per le azioni systemd autorizzate. Nessun terminale remoto è incluso. Le azioni disponibili sono definite in mobile_commands.py e system_commands.py. Il riavvio della macchina richiede anche reboot_enabled. L'esito MQTT del CW non conferma la trasmissione RF.

### Verifica e aggiornamento

```bash
python3 -B /opt/mmdvm-agent/setup_agent.py check
systemctl is-active mmdvm-agent.service
journalctl -u mmdvm-agent.service -n 25 --no-pager
```

Verificare sulla Dashboard che i timestamp avanzino per almeno tre intervalli, i dati siano del nodo giusto e i gateway corrispondano al journal. Controllare separatamente il flusso QSO. Con i controlli abilitati verificare prima lo stato e le ACL, senza avviare trasmissioni. Se manca la telemetria controllare prefisso, broker, CA e orario. Se mancano solo i QSO verificare il topic radio /json. Se il servizio risulta attivo ma il broker rifiuta l'accesso, il controllo systemd da solo non rileva il problema.

Prima di aggiornare salvare privatamente configurazioni, unità e personalizzazioni. Estrarre la nuova versione a parte. Usare i comandi seguenti dalla nuova directory agent, dopo aver verificato le dipendenze. Non usare install.sh su un Agent esistente.

```bash
python3 -B test_offline.py
python3 -B setup_agent.py check
bash update-agent.sh
```

L'aggiornamento controlla la configurazione, salva i moduli gestiti e l'unità in /var/backups/mmdvm-agent, sostituisce solo i file previsti e mantiene i JSON. Copia i database antiripetizione in /var/lib/mmdvm-agent se assenti. Mantiene fermo un Agent già fermo. In caso di errore durante la sostituzione o l'avvio tenta il ripristino. Per tornare manualmente alla versione precedente usare il percorso stampato dal programma.

```bash
bash rollback.sh /var/backups/mmdvm-agent/NOME_BACKUP
```

Il ripristino riguarda codice e unità. Non ripristina modifiche manuali ai JSON o database. Durante migrazione e rollback sospendere i comandi e attendere almeno 35 secondi prima di riprenderli. L'aggiornamento da Admin della Dashboard non aggiorna il ponte. Una perdita di alimentazione durante la copia può richiedere il ripristino manuale. Un servizio di accesso remoto già installato separatamente rimane invariato.

## MQTT topics

A = topic_prefix, e.g. `mmdvm/N0CALL/agent/v1`. B = [MQTT] Name, e.g. `mmdvm/N0CALL`.

| Topic | Publisher → subscriber |
|---|---|
| A/config, A/telemetry, A/status | Agent → Dashboard |
| A/control/command, A/control/response | Dashboard → Agent, Agent → Dashboard |
| A/system/command, A/system/response | Authorized controller → Agent, Agent → controller (TLS) |
| B/json, B/log | MMDVMHost → Dashboard collector |
| B/command, B/response | Authorized client → MMDVMHost, MMDVMHost → client |

## English

This is a standalone repeater-side release candidate for Debian or Raspberry Pi OS with systemd, Python 3 and apt. Start with a working MMDVMHost, a reachable broker and a Multi Dashboard. Use a separate test node and synchronized clocks. Do not reuse a live client ID. The installer leaves radio software, INI files, scheduling, broker and web server unchanged.

### Configure the repeater

Check the active path with `systemctl show mmdvmhost -p ExecStart`. Back up the INI privately. Merge only the relevant keys from [MMDVM.ini.example](MMDVM.ini.example). Preserve calibration and RF settings. In the verified MMDVM-Host branch, [MQTT] Name is the full case-sensitive base B above. Set Host, Port, Keepalive, Auth and credentials. [Log] MQTTLevel=1 can create heavy traffic. Set [Remote Control] Enable=1 for status and radio commands when needed. Restart the affected radio service during a maintenance window only if its configuration changed.

Keep DMRGateway.ini, M17Gateway.ini and NXDNGateway.ini alongside the host INI. DMR uses [Info] Power and Height plus [DMR Network n] Enabled and Name. The DMR, YSF, D-Star and APRS monitors use systemd journals. Historical links become unverified after 300 seconds. M17 uses [Remote Commands] Enable=1 and Port (default 6076) for local UDP status and host queries. Keep this port private. NXDN uses [MQTT] Address, Port, Name, Auth and credentials for json and response. With [Remote Commands] Enable=1 it polls status at most every 30 seconds. Keep this plaintext MQTT connection on a protected network.

### Install and verify

Extract into an empty private folder outside /opt/mmdvm-agent. As root enter the extracted agent folder and run `bash install.sh`. Select en. Confirm the detected INI, Node ID, exact Dashboard prefix A and interval (default 10 seconds, minimum 5). Enter broker information and review the summary. Installation adds python3-paho-mqtt, python3-psutil and ca-certificates. It enables mmdvm-agent.service. If interrupted, inspect /opt/mmdvm-agent and /var/lib/mmdvm-agent before retrying.

All controls default to off. In /opt/mmdvm-agent, agent.json holds switches and paths. broker.json handles telemetry and optional Dashboard radio requests. With control_enabled, mmdvm-broker.json connects to B. With system_control_enabled, system-broker.json requires authentication and TLS. Reboot also requires reboot_enabled. Use separate credentials and per-node ACLs. Use TLS outside protected networks. Set ca_file to an absolute CA path outside home directories when needed. Keep JSON files root-only (0600). The service runs as root for journal/config access and allowlisted systemd actions. No remote shell is included. A separate existing remote access service is left untouched.

Run `python3 -B /opt/mmdvm-agent/setup_agent.py check`, then `systemctl is-active mmdvm-agent` and `journalctl -u mmdvm-agent -n 25 --no-pager`. Verify fresh timestamps for three intervals, gateway state and QSO delivery separately. Check broker ACLs, CA, clock and topic case if data is stale. Service activity alone does not establish MQTT connectivity. A CW acknowledgement does not verify RF output.

### Update and recover

Save a private backup of configuration, customizations and service unit. From the newly extracted agent directory run `python3 -B test_offline.py`, then `python3 -B setup_agent.py check` and `bash update-agent.sh`. The Dashboard updater does not upgrade the Agent. Managed code and unit files are backed up under /var/backups/mmdvm-agent. JSON files are preserved. Existing replay databases are copied to /var/lib/mmdvm-agent if absent. A stopped service stays stopped. Deployment errors trigger a rollback attempt. Power loss may require manual recovery. Run `bash rollback.sh /var/backups/mmdvm-agent/BACKUP_NAME` with the printed backup path to restore code and unit only. Suspend commands during migration or recovery and wait at least 35 seconds before resuming.

Offline tests simulate service operations and installation failures. Live MQTT, RF, systemd startup and hardware compatibility still require a test bench.
