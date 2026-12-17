# Not in the PR: SITL opens its RC input before the parameters are loaded, so
# it does not service SERIALn_PROTOCOL=29. With AP_RCProtocol_CRSF::update()
# patched to look for the port again, this fails at 447096f30a and passes after.
    def CRSFVTXFirstFound(self):
        """test that a CRSF VTX that nothing is set for is left on its channel"""
        port = self.spare_network_port()
        self.customise_SITL_commandline(["--serial5=tcp:%u" % port], wipe=True)
        self.set_parameters({
            "SERIAL5_PROTOCOL": 29,  # Crossfire VTX
            "VTX_ENABLE": 1,
        })
        self.context_set_speedup(1)
        self.reboot_sitl()
        vtx = vehicle_test_suite.CRSFVTX(("127.0.0.1", port))
        vtx.frequency = 5732
        vtx.pitmode = True
        vtx.connect()
        self.context_collect("STATUSTEXT")
        tstart = self.get_sim_time()
        while self.get_sim_time_cached() - tstart < 12:
            # it is heard from for a while before it gives its settings
            vtx.write_frame(0x08, bytes(8))  # battery
            if self.get_sim_time_cached() - tstart > 6:
                vtx.write_vtx_telem()
            vtx.update_vtx()
            self.delay_sim_time(0.1, reason="VTX frames to be due")
        self.wait_statustext("VTX: R3 5732MHz", check_context=True, timeout=5)
        if len(vtx.commands) != 0:
            raise NotAchievedException("Sent %s to a VTX that nothing is set for" % vtx.commands)
        for (name, value) in ("VTX_BAND", 4), ("VTX_CHANNEL", 2), ("VTX_FREQ", 5732), ("VTX_OPTIONS", 1):
            self.assert_parameter_value(name, value)
        self.reboot_sitl()

