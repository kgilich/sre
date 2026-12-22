# NGINX

Dashboard: *NGINX*. For errors and latency use *Service / RED*.

## NginxDown

**Impact:** Everything behind it is unreachable, unless other instances take over.

**Check:** `systemctl status nginx`, `sudo nginx -t`, and the error log. If NGINX runs, check whether the exporter may read the `stub_status` page.

**Fix:** Correct or revert the configuration, test it with `nginx -t`, then start it. Usual causes are an invalid configuration, a missing certificate file, or an occupied port.

## NginxDroppingConnections

**Impact:** Some clients cannot connect.

**Check:** `grep -E 'worker_connections|Too many open files' /var/log/nginx/error.log`.

**Fix:** Raise `worker_connections` and `worker_rlimit_nofile` together. As a proxy, every client needs two connections. Slow upstreams also keep connections open, so check them.
