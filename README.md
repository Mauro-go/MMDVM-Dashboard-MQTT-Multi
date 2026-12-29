# MMDVM Dashboard MQTT Multi · 0.2.0-rc1

## Italiano

Pacchetto server per collaudo su VM Debian 13 con systemd. Il file VERSION usa 0.2.0 per il formato numerico del server. Installare l'Agent separatamente su ciascun ponte. Il server comprende pagine pubbliche, Admin, Gestione Multi, collector MQTT, Telegram opzionale, aggiornamento database e strumenti di aggiornamento applicativo. Nessun terminale remoto incluso.

### Prima installazione

Usare una VM pulita con snapshot, orologio sincronizzato, DNS, accesso APT e porta 8090 locale libera. Estrarre lo ZIP fuori da /opt. Da root, nella cartella estratta, eseguire i comandi seguenti. Node.js è opzionale per controllare anche il JavaScript.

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

Questa RC serve per una nuova installazione. Non eseguire l'installer sopra 0.1.4. Il timer mmdvm-multi-update.timer resta disattivato. L'origine ammessa è indicata in UPDATE_REPOSITORY. Prima di attivare il worker occorre pubblicare e collaudare una release compatibile, inclusi backup e ripristino. Il controllo versione Agent non installa software sul ponte.

Prima di qualsiasi prova di aggiornamento creare uno snapshot coerente a VM spenta. Conservare separatamente e in modo protetto config, data (incluso multi), /var/lib/mmdvm-dashboard-multi, unità systemd e configurazioni Apache e Mosquitto. Contengono segreti. Se il test fallisce spegnere la VM di prova, ripristinare lo snapshot e ripetere i controlli sopra. Evitare due istanze connesse agli stessi topic di comando.

## English

Server release candidate for a fresh Debian 13 systemd VM. Install the separate MQTT Agent on each repeater. No remote shell is included. Take an offline snapshot and extract outside /opt. Run the first command block as root, replacing the final argument it with en. Some diagnostics and Multi labels remain Italian. Type INSTALLA to confirm.

- Match the callsign, Agent node ID and prefix in agent.json. For [MQTT] Name=mmdvm/N0CALL use mmdvm/N0CALL/json as the event topic on the tested host build. Check the actual INI and Agent guide before changing anything. Leave radio controls off for monitoring.
- Use an accessible authenticated TLS broker for remote sites. The bundled local broker listens on loopback only. Configure a separate Agent broker in Admin if needed.
- Use HTTPS with a dedicated hostname. Replace the initial self-signed certificate. Existing external proxies on the same host must preserve Host and forward / to http://127.0.0.1:8090/. Read /var/lib/mmdvm-dashboard-multi/setup-token privately and activate /api/admin/. Add independent nodes at /admin/multi/ with unique topics and prefixes.
- Run the maintenance commands above. Check real activity, node isolation and language selection. ID databases refresh weekly. The application update timer is disabled pending a compatible tested release. Do not overwrite an existing deployment. Protect configuration, data, admin state and service files. Restore the offline snapshot if testing fails.
