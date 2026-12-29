/* SPDX-License-Identifier: MPL-2.0
 * Copyright (c) 2026 Diridium Technologies Inc. */

package com.diridium.oie.cache;

import com.mirth.connect.model.Channel;
import com.mirth.connect.model.ServerEventContext;
import com.mirth.connect.plugins.ChannelPlugin;

/**
 * Puts the caches' {@link CacheLookup} handles back in the global map before channels deploy. Redeploy All
 * clears the global map (server setting "Clear global map on redeploy", on by default) between undeploying
 * and deploying the channels. The cached entries are kept.
 *
 * <p>The engine calls {@link #deploy(ServerEventContext)} once per deploy, before any channel's deploy
 * script and after the Global Deploy script, so this is too late for lookups in the Global Deploy script.</p>
 */
public class CacheChannelPlugin implements ChannelPlugin {

    @Override
    public String getPluginPointName() {
        return CacheServletInterface.PLUGIN_NAME;
    }

    @Override
    public void start() {
    }

    @Override
    public void stop() {
    }

    @Override
    public void deploy(ServerEventContext context) {
        CacheManager.getInstance().restoreLookups();
    }

    @Override
    public void deploy(Channel channel, ServerEventContext context) {
    }

    @Override
    public void undeploy(ServerEventContext context) {
    }

    @Override
    public void undeploy(String channelId, ServerEventContext context) {
    }

    @Override
    public void save(Channel channel, ServerEventContext context) {
    }

    @Override
    public void remove(Channel channel, ServerEventContext context) {
    }
}
