# Outside-in probes

Seen from blackbox_exporter, so the path includes DNS, network, load balancer and TLS.

## ProbeFailing

**Impact:** Users probably cannot reach the endpoint at all.

**Check:** 1. From another network: `curl -sv https://<target>`. The step that fails (DNS, connect, TLS, HTTP) names the suspect.
2. Ask the exporter for details: `http://<blackbox>:9115/probe?target=<target>&module=<module>&debug=true`.
3. Do all targets fail? Then the network of the exporter itself is the likely cause.

**Fix:** DNS: check recent record changes and domain expiry. Connect: load balancer, firewall, no healthy backends. TLS: see the certificate alerts below. HTTP errors: continue on *Service / RED*.

## TLSCertificateExpiringSoon

**Impact:** None yet. In at most 14 days every client will refuse to connect.

**Check:** ```shell
echo | openssl s_client -connect <host>:443 -servername <host> 2>/dev/null | openssl x509 -noout -dates -issuer
```
With cert-manager: `kubectl describe certificate,certificaterequest,order,challenge -n <namespace>`.

**Fix:** Repair the automatic renewal. Usual causes are a blocked HTTP-01 path, changed DNS credentials, or a CAA record. If the certificate was already renewed, the server only needs a reload to pick it up.

## TLSCertificateExpiryImminent

**Impact:** An outage for all clients, with a known date.

**Check:** The same as [TLSCertificateExpiringSoon](#tlscertificateexpiringsoon).

**Fix:** Do not wait for the automation: issue and install a certificate by hand now, reload the server, and verify from the outside. Repair the automation afterwards.
