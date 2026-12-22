# Rule tests

Each scenario contains broken and healthy targets. The assertion lists **every** alert
that may fire, so a false alarm fails the test just like a missing alert.

```shell
promtool test rules rules/tests/*.yaml
```

A series such as `100-1x60` starts at 100, decreases by 1 and has 60 further samples.
