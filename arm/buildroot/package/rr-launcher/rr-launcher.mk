RR_LAUNCHER_SITE = $(BR2_EXTERNAL_RR_CARD_PATH)/../launcher
RR_LAUNCHER_SITE_METHOD = local
RR_LAUNCHER_LICENSE = GPL-3.0-or-later

define RR_LAUNCHER_BUILD_CMDS
	$(TARGET_MAKE_ENV) $(MAKE) -C $(@D) clean
	$(TARGET_MAKE_ENV) $(MAKE) -C $(@D) CC="$(TARGET_CC)" CFLAGS="$(TARGET_CFLAGS) -std=c11" rr-launcher
endef

define RR_LAUNCHER_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/rr-launcher $(TARGET_DIR)/usr/bin/rr-launcher
endef

$(eval $(generic-package))
