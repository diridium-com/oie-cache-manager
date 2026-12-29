# Design notes

Decisions in this plugin that can look wrong in the code, and what the tests leave out. Started 2026-12-29, for 1.3.1.

## Cache entries in the global map

Channels reach a cache through an entry in the global map, `$g('name')`. The entry holds only the cache's name. The cached data and the connection pool are in `CacheManager`, so clearing the global map loses no data.

The plugin checks for missing entries on every deploy, not only on Redeploy All, because the engine calls `ChannelPlugin.deploy` for both and does not say which one it is. The plugin never overwrites a key that is already there, even if its value is not a cache entry.

The engine runs the Global Deploy script before it calls the plugin. A lookup in that script therefore still fails after Redeploy All, unless the README's script is pasted at the top of it.

## Saving a definition

Saving builds a new, empty cache with its own connection pool and closes the old pool straight away. A query running on the old pool is cut off, and that lookup fails.

This was measured on 1.3.0 with OIE 4.7.0 and a PostgreSQL lookup table: four channel threads, a query that takes 0.3 seconds, and 18 saves. 70 lookups failed with "Socket closed", and each worked when tried again straight away. With a fast query, or a value already cached, none failed. The README documents the failure. The code was not changed.

## Known limits

- Lookups have no query timeout (issue #19).
- With the jTDS driver, the startup table check searches every schema in the engine's database (issue #24).

## Not covered by the tests

- A cache deleted or renamed while a deploy is putting its entry back.
- The role-based-access-control plugin (rbac) on databases other than Derby. The permission checks run before the plugin's code and do not depend on the database.
- Lookups, and the settings tab being hidden, with rbac installed.
