import sys
R=sys.argv[1]+'/libraries/AP_HAL_ChibiOS/'
def sub(f,*prs):
    s=open(R+f).read()
    for a,b in prs:
        assert s.count(a)==1,(f,s.count(a),a[:70]); s=s.replace(a,b)
    open(R+f,'w').write(s)
sub('RCOutput.cpp',
('''#if AP_HAL_SHARED_DMA_ENABLED && !defined(RP2350)
    if (''','''    {
        extern volatile bool t_new; extern volatile uint32_t t_n[4];
        static uint32_t last;
        t_n[0]++;
        if (AP_HAL::timeout_remaining(cycle_start_us, rcout_micros(), timeout_period_us) < group.dshot_pulse_time_us) {
            t_n[1]++;
            if (!t_new) { return; }
        }
        const uint32_t nw = AP_HAL::micros();
        t_n[2]++; t_n[3] = MAX(t_n[3], nw - last); last = nw;
    }
#if AP_HAL_SHARED_DMA_ENABLED && !defined(RP2350)
    if ('''))
sub('PIOUART.cpp',
('''        && (changed & (OPTION_RXINV | OPTION_TXINV | OPTION_HDPLEX
                       | OPTION_PULLDOWN_RX | OPTION_PULLDOWN_TX)) != 0) {''','''        && (changed & (OPTION_RXINV | OPTION_TXINV | OPTION_HDPLEX
                       | (t_unew ? (OPTION_PULLDOWN_RX | OPTION_PULLDOWN_TX) : 0))) != 0) {'''),
('''bool PIORXDriver::_set_options(uint16_t options)''','''volatile bool t_unew = true;
bool PIORXDriver::_set_options(uint16_t options)'''))
sub('RCOutput_serial.cpp',
('void RCOutput::update_channel_masks() {\n','''volatile bool t_new = true; volatile uint32_t t_n[4]; extern volatile bool t_unew;
static const char *pad16() { const uint32_t p = *(volatile uint32_t *)(0x40038000U + 4U + 4U * 16U); return (p & 4U) ? ((p & 8U) ? "both" : "down") : ((p & 8U) ? "up" : "none"); }
void RCOutput::update_channel_masks() {
    {
        static uint32_t k, t0; k++;
        const uint32_t nw = AP_HAL::millis();
        if (k > 15 && nw - t0 >= 2000) {
            uint32_t v[4]; for (uint8_t i = 0; i < 4; i++) { v[i] = t_n[i]; t_n[i] = 0; }
            GCS_SEND_TEXT(MAV_SEVERITY_INFO, "D%u ms%u a%u l%u s%u g%u p%u", t_new, unsigned(nw - t0), unsigned(v[0]), unsigned(v[1]), unsigned(v[2]), unsigned(v[3]), unsigned(pwm_group_list[0].dshot_pulse_time_us));
            t_new = !t_new; t0 = nw;
        }
        static uint8_t ud; static uint32_t ut;
        if (k > 15 && ud < 3 && nw - ut > 3000) {
            ut = nw; t_unew = ud & 1; ud++;
            auto *u = hal.serial(4); const uint16_t o = u->get_options();
            const uint16_t pd = AP_HAL::UARTDriver::OPTION_PULLDOWN_RX | AP_HAL::UARTDriver::OPTION_PULLDOWN_TX;
            const char *c = pad16();
            u->end(); u->set_options(o & ~pd); u->begin(4800); const char *a = pad16();
            u->set_options(o | pd); const char *b = pad16();
            u->set_options(o & ~pd); const char *d = pad16();
            t_unew = true; u->end(); u->set_options(o); u->begin(4800);
            GCS_SEND_TEXT(MAV_SEVERITY_INFO, "P%u opt%x was %s open %s +pd %s -pd %s", (ud - 1) & 1, o, c, a, b, d);
        }
    }
'''))
