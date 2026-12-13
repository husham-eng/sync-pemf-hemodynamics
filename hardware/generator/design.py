# EMPULSE controller carrier board - single source of truth for schematic + PCB
# Each component: ref, (lib, symbol), value, footprint, {pin: net}, group, optional extra fields
FP_R='Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'
FP_C='Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm'
FP_JST3='Connector_JST:JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical'
FP_T2='TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal'
FP_T4='TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-4-5.08_1x04_P5.08mm_Horizontal'
ESP_PINS = [  # (pin, name, type, net)  left header J2 = 1..19, right header J3 = 20..38
 (1,'3V3','power_out','+3V3'),(2,'EN','input',None),(3,'IO36/VP','input','ECG_LOP'),(4,'IO39/VN','input','ECG_LOM'),
 (5,'IO34','input','ECG_IN'),(6,'IO35','input','HALL_ADC'),(7,'IO32','bidirectional','P1_ADC'),(8,'IO33','bidirectional','P2_ADC'),
 (9,'IO25/DAC1','bidirectional','DAC_ECG'),(10,'IO26','bidirectional','RPWM_3V'),(11,'IO27','bidirectional','LPWM_3V'),
 (12,'IO14','bidirectional','EN_3V'),(13,'IO12','bidirectional',None),(14,'GND','power_in','GND'),(15,'IO13','bidirectional','PUMP_3V'),
 (16,'SD2','bidirectional',None),(17,'SD3','bidirectional',None),(18,'CMD','bidirectional',None),(19,'5V','power_in','+5V'),
 (20,'GND','power_in','GND'),(21,'IO23','bidirectional','HX_SCK'),(22,'IO22','bidirectional','I2C_SCL'),(23,'TX0','bidirectional',None),
 (24,'RX0','bidirectional',None),(25,'IO21','bidirectional','I2C_SDA'),(26,'GND','power_in','GND'),(27,'IO19','bidirectional','HX_DT'),
 (28,'IO18','bidirectional','ESTOP_SENSE'),(29,'IO5','bidirectional',None),(30,'IO17','bidirectional','RELAY_3V'),(31,'IO16','bidirectional',None),
 (32,'IO4','bidirectional','SYNC_LED'),(33,'IO0','bidirectional',None),(34,'IO2','bidirectional','IS_ADC'),(35,'IO15','bidirectional','OW_DQ'),
 (36,'SD1','bidirectional',None),(37,'SD0','bidirectional',None),(38,'CLK','bidirectional',None)]

def C(ref,ls,value,fp,pins,group,desc=''):
    return dict(ref=ref,lib=ls[0],sym=ls[1],value=value,fp=fp,pins={str(k):v for k,v in pins.items()},group=group,desc=desc)

R=('Device','R'); CAP=('Device','C'); CPOL=('Device','C_Polarized')
COMPONENTS=[
 # ---- MCU
 C('U1',('EMPULSE','ESP32-DevKitC-V4'),'ESP32-DevKitC-V4','EMPULSE:ESP32-DevKitC-V4_Socket',{p:n for p,_,_,n in ESP_PINS},'MCU','ESP32 DevKitC V4 plugged into two 1x19 sockets'),
 # ---- Power
 C('J1',('Connector','Screw_Terminal_01x02'),'24V IN',FP_T2,{1:'VIN_24',2:'GND'},'POWER','24 V / 10 A supply'),
 C('F1',('Device','Fuse'),'10A ATO mini',"Fuse:Fuseholder_Blade_Mini_Keystone_3568",{1:'VIN_24',2:'+24V_F'},'POWER'),
 C('D1',('Device','D_Schottky'),'SB560 (5A)','Diode_THT:D_DO-201AD_P15.24mm_Horizontal',{1:'+24V',2:'+24V_F'},'POWER','reverse-polarity protection'),
 C('J2',('Connector','Screw_Terminal_01x02'),'E-STOP (NC)',FP_T2,{1:'+24V',2:'+24V_SW'},'POWER','external NC mushroom E-stop in series with the coil/pump supply'),
 C('J3',('Connector','Screw_Terminal_01x02'),'BTS7960 B+/B-',FP_T2,{1:'+24V_SW',2:'GND'},'POWER','power to the BTS7960 module'),
 C('C1',CPOL,'470uF 35V','Capacitor_THT:CP_Radial_D10.0mm_P5.00mm',{1:'+24V_SW',2:'GND'},'POWER'),
 C('U2',('Regulator_Switching','R-78E5.0-0.5'),'R-78E5.0-1.0','Converter_DCDC:Converter_DCDC_RECOM_R-78E-0.5_THT',{1:'+24V',2:'GND',3:'+5V'},'POWER','24 V -> 5 V switching regulator (pin-compatible 1 A part)'),
 C('C2',CPOL,'10uF 50V','Capacitor_THT:CP_Radial_D6.3mm_P2.50mm',{1:'+24V',2:'GND'},'POWER'),
 C('C3',CPOL,'22uF 16V','Capacitor_THT:CP_Radial_D5.0mm_P2.00mm',{1:'+5V',2:'GND'},'POWER'),
 C('R1',R,'2k2',FP_R,{1:'+5V',2:'PWR_LED_A'},'POWER'),
 C('D2',('Device','LED'),'GREEN 5V','LED_THT:LED_D3.0mm',{1:'GND',2:'PWR_LED_A'},'POWER'),
 C('R22',R,'100k',FP_R,{1:'+24V_SW',2:'ESTOP_SENSE'},'POWER','E-stop sense divider (24 V -> 2.6 V)'),
 C('R23',R,'12k',FP_R,{1:'ESTOP_SENSE',2:'GND'},'POWER'),
 C('C8',CAP,'100nF',FP_C,{1:'ESTOP_SENSE',2:'GND'},'POWER'),
 # ---- Level shift 3.3 V -> 5 V
 C('U3',('74xx','74LS125'),'74AHCT125','Package_DIP:DIP-14_W7.62mm',
   {1:'GND',2:'RPWM_3V',3:'RPWM_5V',4:'GND',5:'LPWM_3V',6:'LPWM_5V',10:'GND',9:'EN_3V',8:'EN_5V',13:'GND',12:'PUMP_3V',11:'PUMP_5V',14:'+5V',7:'GND'},'DRIVE','3.3 V -> 5 V buffer (use AHCT/HCT, not LS)'),
 C('C4',CAP,'100nF',FP_C,{1:'+5V',2:'GND'},'DRIVE'),
 C('R2',R,'10k',FP_R,{1:'RPWM_3V',2:'GND'},'DRIVE','boot-time pull-downs keep the coil off'),
 C('R3',R,'10k',FP_R,{1:'LPWM_3V',2:'GND'},'DRIVE'),
 C('R4',R,'10k',FP_R,{1:'EN_3V',2:'GND'},'DRIVE'),
 C('R5',R,'10k',FP_R,{1:'PUMP_3V',2:'GND'},'DRIVE'),
 C('J4',('Connector_Generic','Conn_01x08'),'BTS7960 CTRL','Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical',
   {1:'RPWM_5V',2:'LPWM_5V',3:'EN_5V',4:'EN_5V',5:'IS_R',6:None,7:'+5V',8:'GND'},'DRIVE','to BTS7960 module: RPWM LPWM R_EN L_EN R_IS L_IS VCC GND'),
 C('R6',R,'10k',FP_R,{1:'IS_R',2:'IS_ADC'},'DRIVE','coil current sense (optional)'),
 C('R7',R,'1k',FP_R,{1:'IS_R',2:'GND'},'DRIVE','IS load; DNP if module already has one'),
 C('D3',('Device','D_Zener'),'1N4728A 3V3','Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal',{1:'IS_ADC',2:'GND'},'DRIVE'),
 # ---- Pump
 C('Q1',('Transistor_FET','IRLZ44N'),'IRLZ44N','Package_TO_SOT_THT:TO-220-3_Vertical',{1:'PUMP_G',2:'PUMP_N',3:'GND'},'PUMP'),
 C('R8',R,'100',FP_R,{1:'PUMP_5V',2:'PUMP_G'},'PUMP'),
 C('R9',R,'10k',FP_R,{1:'PUMP_G',2:'GND'},'PUMP'),
 C('D4',('Diode','1N5822'),'1N5822','Diode_THT:D_DO-201AD_P15.24mm_Horizontal',{1:'+24V_SW',2:'PUMP_N'},'PUMP','pump flyback'),
 C('J5',('Connector','Screw_Terminal_01x02'),'PUMP 24V',FP_T2,{1:'+24V_SW',2:'PUMP_N'},'PUMP','24 V diaphragm pump'),
 # ---- Coil + sham relay
 C('J6',('Connector','Screw_Terminal_01x02'),'FROM BTS7960 OUT',FP_T2,{1:'COIL_P',2:'COIL_N'},'COIL','BTS7960 M+ / M-'),
 C('J7',('Connector','Screw_Terminal_01x04'),'COIL A1 A2 B1 B2',FP_T4,{1:'COIL_P',2:'COIL_A2',3:'COIL_B1',4:'COIL_B2'},'COIL','bifilar coil: winding A (A1-A2), winding B (B1-B2)'),
 C('K1',('Relay','G2RL-2'),'G2RL-2 5VDC','Relay_THT:Relay_DPDT_Omron_G2RL-2',
   {11:'COIL_A2',12:'COIL_B1',14:'COIL_B2',21:'COIL_N',22:'COIL_B2',24:'COIL_B1','A1':'+5V','A2':'RLY_N'},'COIL','de-energised = ACTIVE (aiding), energised = SHAM (opposing)'),
 C('Q2',('Transistor_BJT','BC337'),'BC337','Package_TO_SOT_THT:TO-92_Inline',{1:'RLY_N',2:'RLY_B',3:'GND'},'COIL'),
 C('R10',R,'1k',FP_R,{1:'RELAY_3V',2:'RLY_B'},'COIL'),
 C('R11',R,'10k',FP_R,{1:'RELAY_3V',2:'GND'},'COIL'),
 C('D5',('Diode','1N4148'),'1N4148','Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal',{1:'+5V',2:'RLY_N'},'COIL'),
 # ---- Sensors
 C('J8',('Connector_Generic','Conn_01x03'),'HALL DRV5055',FP_JST3,{1:'+3V3',2:'HALL_RAW',3:'GND'},'SENSE','field probe at the vessel'),
 C('R12',R,'1k',FP_R,{1:'HALL_RAW',2:'HALL_ADC'},'SENSE'),
 C('C5',CAP,'100nF',FP_C,{1:'HALL_ADC',2:'GND'},'SENSE'),
 C('J9',('Connector_Generic','Conn_01x03'),'P1 MPX5050',FP_JST3,{1:'+5V',2:'P1_RAW',3:'GND'},'SENSE','upstream pressure'),
 C('R13',R,'10k',FP_R,{1:'P1_RAW',2:'P1_ADC'},'SENSE'),
 C('R14',R,'20k',FP_R,{1:'P1_ADC',2:'GND'},'SENSE'),
 C('C6',CAP,'100nF',FP_C,{1:'P1_ADC',2:'GND'},'SENSE'),
 C('J10',('Connector_Generic','Conn_01x03'),'P2 MPX5050',FP_JST3,{1:'+5V',2:'P2_RAW',3:'GND'},'SENSE','downstream pressure'),
 C('R15',R,'10k',FP_R,{1:'P2_RAW',2:'P2_ADC'},'SENSE'),
 C('R16',R,'20k',FP_R,{1:'P2_ADC',2:'GND'},'SENSE'),
 C('C7',CAP,'100nF',FP_C,{1:'P2_ADC',2:'GND'},'SENSE'),
 C('J11',('Connector_Generic','Conn_01x03'),'TEMP COIL',FP_JST3,{1:'+3V3',2:'OW_DQ',3:'GND'},'SENSE','DS18B20 on coil'),
 C('J12',('Connector_Generic','Conn_01x03'),'TEMP BATH',FP_JST3,{1:'+3V3',2:'OW_DQ',3:'GND'},'SENSE','DS18B20 in bath / fluid'),
 C('R17',R,'4k7',FP_R,{1:'+3V3',2:'OW_DQ'},'SENSE'),
 C('J15',('Connector_Generic','Conn_01x04'),'LOAD CELL HX711','Connector_PinSocket_2.54mm:PinSocket_1x04_P2.54mm_Vertical',{1:'+3V3',2:'HX_DT',3:'HX_SCK',4:'GND'},'SENSE','organ-bath force transducer'),
 # ---- Physiological sync
 C('J13',('Connector_Generic','Conn_01x06'),'AD8232 ECG','Connector_PinSocket_2.54mm:PinSocket_1x06_P2.54mm_Vertical',
   {1:'GND',2:'+3V3',3:'ECG_AOUT',4:'ECG_LOM',5:'ECG_LOP',6:'+3V3'},'SYNC','AD8232 module: GND 3.3V OUTPUT LO- LO+ SDN'),
 C('JP1',('Jumper','Jumper_3_Open'),'ECG SRC','Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical',{1:'ECG_AOUT',2:'ECG_IN',3:'DAC_ECG'},'SYNC','1-2 = AD8232, 2-3 = internal synthetic ECG loop-back'),
 C('J14',('Connector_Generic','Conn_01x02'),'ECG SIM OUT','Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical',{1:'DAC_ECG',2:'GND'},'SYNC','synthetic ECG to scope / external device'),
 C('J16',('Connector_Generic','Conn_01x04'),'PPG MAX30102','Connector_PinSocket_2.54mm:PinSocket_1x04_P2.54mm_Vertical',{1:'+3V3',2:'I2C_SCL',3:'I2C_SDA',4:'GND'},'SYNC','pulse sensor (finger clip)'),
 C('R18',R,'4k7',FP_R,{1:'+3V3',2:'I2C_SCL'},'SYNC'),
 C('R19',R,'4k7',FP_R,{1:'+3V3',2:'I2C_SDA'},'SYNC'),
 C('R20',R,'220',FP_R,{1:'SYNC_LED',2:'LED_EXT_A'},'SYNC'),
 C('J17',('Connector_Generic','Conn_01x02'),'CAMERA LED',FP_T2 if False else 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical',{1:'LED_EXT_A',2:'GND'},'SYNC','LED placed inside the camera frame'),
 C('R21',R,'1k',FP_R,{1:'SYNC_LED',2:'STIM_LED_A'},'SYNC'),
 C('D6',('Device','LED'),'RED STIM','LED_THT:LED_D3.0mm',{1:'GND',2:'STIM_LED_A'},'SYNC'),
 # ---- Mechanical
 C('H1',('Mechanical','MountingHole'),'M3','MountingHole:MountingHole_3.2mm_M3_Pad',{},'MECH'),
 C('H2',('Mechanical','MountingHole'),'M3','MountingHole:MountingHole_3.2mm_M3_Pad',{},'MECH'),
 C('H3',('Mechanical','MountingHole'),'M3','MountingHole:MountingHole_3.2mm_M3_Pad',{},'MECH'),
 C('H4',('Mechanical','MountingHole'),'M3','MountingHole:MountingHole_3.2mm_M3_Pad',{},'MECH'),
]
GROUP_TITLES={'MCU':'MCU: ESP32-DevKitC-V4','POWER':'POWER 24 V IN, E-STOP, 5 V','DRIVE':'COIL DRIVE: level shift + BTS7960','PUMP':'PULSATILE PUMP DRIVER',
 'COIL':'COIL + SHAM RELAY (bifilar)','SENSE':'SENSORS: Hall, pressure, temperature, load cell','SYNC':'PHYSIOLOGICAL SYNC: ECG, PPG, camera LED','MECH':'MECHANICAL'}
POWER_FLAG_NETS=['VIN_24','GND','+24V','+24V_SW']
