#!/bin/bash
#
# Package the appliance as a VirtualBox OVA for Apple Silicon (VirtualBox 7.1 or later): an OVF
# with an embedded <vbox:Machine> that declares the ARM platform, a stream-optimized VMDK and a
# SHA256 manifest.  Expects $OUT/$NAME-disk1.vmdk (build.sh package makes it).
#
# Settings: NAT networking, bidirectional shared clipboard and drag-and-drop (the Guest Additions
# in the image do the guest half), VMSVGA display, EFI, VirtIO SCSI storage.
#  - Storage is VirtIO SCSI: VirtualBox's Arm platform has no bootable SATA/AHCI disk and the
#    firmware falls through to the UEFI Shell.
#  - No <MediaRegistry> in <vbox:Machine>: with one, a clean import fails (NS_ERROR_INVALID_ARG)
#    because the entry collides with the medium the importer creates.
#
set -euo pipefail
OUT="${OUT:?}"; cd "$OUT"
NAME="${NAME:-labtainer-arm64}"; VMDK=$NAME-disk1.vmdk
CPUS="${CPUS:-4}"; MEM_MB="${MEM_MB:-8192}"; DISK_GB="${DISK_GB:-60}"
[ -f "$VMDK" ] || { echo "missing $VMDK"; exit 1; }
SIZE=$(stat -c %s "$VMDK"); CAP=$((DISK_GB * 1024 * 1024 * 1024))
MUUID=$(uuidgen); DUUID=$(uuidgen)
MAC=080027$(od -An -N3 -tx1 /dev/urandom | tr -d ' \n' | tr a-f A-F)
cat > $NAME.ovf <<X
<?xml version="1.0"?>
<Envelope ovf:version="1.0" xml:lang="en-US" xmlns="http://schemas.dmtf.org/ovf/envelope/1" xmlns:ovf="http://schemas.dmtf.org/ovf/envelope/1" xmlns:rasd="http://schemas.dmtf.org/wbem/wscim/1/cim-schema/2/CIM_ResourceAllocationSettingData" xmlns:vssd="http://schemas.dmtf.org/wbem/wscim/1/cim-schema/2/CIM_VirtualSystemSettingData" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:vbox="http://www.virtualbox.org/ovf/machine">
  <References>
    <File ovf:id="file1" ovf:href="$VMDK" ovf:size="$SIZE"/>
  </References>
  <DiskSection>
    <Info>List of the virtual disks used in the package</Info>
    <Disk ovf:capacity="$CAP" ovf:diskId="vmdisk1" ovf:fileRef="file1" ovf:format="http://www.vmware.com/interfaces/specifications/vmdk.html#streamOptimized" vbox:uuid="$DUUID"/>
  </DiskSection>
  <NetworkSection>
    <Info>Logical networks used in the package</Info>
    <Network ovf:name="NAT">
      <Description>Logical network used by this appliance.</Description>
    </Network>
  </NetworkSection>
  <VirtualSystem ovf:id="$NAME">
    <Info>A virtual machine</Info>
    <OperatingSystemSection ovf:id="96">
      <Info>The kind of installed guest operating system</Info>
      <Description>Ubuntu (ARM 64-bit)</Description>
      <vbox:OSType ovf:required="false">Ubuntu_arm64</vbox:OSType>
    </OperatingSystemSection>
    <VirtualHardwareSection>
      <Info>Virtual hardware requirements for a virtual machine</Info>
      <System>
        <vssd:ElementName>Virtual Hardware Family</vssd:ElementName>
        <vssd:InstanceID>0</vssd:InstanceID>
        <vssd:VirtualSystemIdentifier>$NAME</vssd:VirtualSystemIdentifier>
        <vssd:VirtualSystemType>virtualbox-2.2</vssd:VirtualSystemType>
      </System>
      <Item>
        <rasd:Caption>$CPUS virtual CPU</rasd:Caption>
        <rasd:Description>Number of virtual CPUs</rasd:Description>
        <rasd:ElementName>$CPUS virtual CPU</rasd:ElementName>
        <rasd:InstanceID>1</rasd:InstanceID>
        <rasd:ResourceType>3</rasd:ResourceType>
        <rasd:VirtualQuantity>$CPUS</rasd:VirtualQuantity>
      </Item>
      <Item>
        <rasd:AllocationUnits>MegaBytes</rasd:AllocationUnits>
        <rasd:Caption>$MEM_MB MB of memory</rasd:Caption>
        <rasd:Description>Memory Size</rasd:Description>
        <rasd:ElementName>$MEM_MB MB of memory</rasd:ElementName>
        <rasd:InstanceID>2</rasd:InstanceID>
        <rasd:ResourceType>4</rasd:ResourceType>
        <rasd:VirtualQuantity>$MEM_MB</rasd:VirtualQuantity>
      </Item>
      <Item>
        <rasd:Address>0</rasd:Address>
        <rasd:Caption>virtioSCSIController0</rasd:Caption>
        <rasd:Description>VirtIO SCSI Controller</rasd:Description>
        <rasd:ElementName>virtioSCSIController0</rasd:ElementName>
        <rasd:InstanceID>3</rasd:InstanceID>
        <rasd:ResourceSubType>VirtioSCSI</rasd:ResourceSubType>
        <rasd:ResourceType>20</rasd:ResourceType>
      </Item>
      <Item>
        <rasd:AutomaticAllocation>true</rasd:AutomaticAllocation>
        <rasd:Caption>Ethernet adapter on 'NAT'</rasd:Caption>
        <rasd:Connection>NAT</rasd:Connection>
        <rasd:ElementName>Ethernet adapter on 'NAT'</rasd:ElementName>
        <rasd:InstanceID>4</rasd:InstanceID>
        <rasd:ResourceSubType>E1000</rasd:ResourceSubType>
        <rasd:ResourceType>10</rasd:ResourceType>
      </Item>
      <Item>
        <rasd:AddressOnParent>0</rasd:AddressOnParent>
        <rasd:Caption>disk1</rasd:Caption>
        <rasd:Description>Disk Image</rasd:Description>
        <rasd:ElementName>disk1</rasd:ElementName>
        <rasd:HostResource>/disk/vmdisk1</rasd:HostResource>
        <rasd:InstanceID>5</rasd:InstanceID>
        <rasd:Parent>3</rasd:Parent>
        <rasd:ResourceType>17</rasd:ResourceType>
      </Item>
    </VirtualHardwareSection>
    <vbox:Machine ovf:required="false" version="1.20-macosx" uuid="{$MUUID}" name="$NAME" OSType="Ubuntu_arm64" snapshotFolder="Snapshots" lastStateChange="$(date -u +%FT%TZ)">
      <ovf:Info>Complete VirtualBox machine configuration in VirtualBox format</ovf:Info>
      <Platform architecture="ARM">
        <CPU count="$CPUS"/>
        <Chipset type="ARMv8Virtual"/>
        <arm/>
      </Platform>
      <Hardware>
        <Memory RAMSize="$MEM_MB"/>
        <HID Pointing="USBTablet" Keyboard="USBKeyboard"/>
        <Firmware type="EFI"/>
        <Clipboard mode="Bidirectional"/>
        <DragAndDrop mode="Bidirectional"/>
        <Display controller="VMSVGA" VRAMSize="128"/>
        <USB>
          <Controllers>
            <Controller name="xHCI" type="XHCI"/>
          </Controllers>
        </USB>
        <Network>
          <Adapter slot="0" enabled="true" MACAddress="$MAC" type="82540EM">
            <NAT/>
          </Adapter>
        </Network>
        <StorageControllers>
          <StorageController name="VirtIO" type="VirtioSCSI" PortCount="1" useHostIOCache="false" Bootable="true">
            <AttachedDevice type="HardDisk" hotpluggable="false" port="0" device="0">
              <Image uuid="{$DUUID}"/>
            </AttachedDevice>
          </StorageController>
        </StorageControllers>
      </Hardware>
    </vbox:Machine>
  </VirtualSystem>
</Envelope>
X
python3 -c "import xml.dom.minidom,sys; xml.dom.minidom.parse('$NAME.ovf')" && echo "ovf: well-formed"
grep -q 'type="VirtioSCSI"' $NAME.ovf && ! grep -qi 'AHCI' $NAME.ovf && echo "ovf: VirtIO SCSI storage (Arm-bootable)" || { echo "ovf: storage controller is not VirtIO SCSI"; exit 1; }
grep -q '<MediaRegistry>' $NAME.ovf && { echo "ovf: MediaRegistry present, a clean import would fail"; exit 1; } || echo "ovf: no MediaRegistry (clean import OK)"
grep -q '<Clipboard mode="Bidirectional"/>' $NAME.ovf && echo "ovf: shared clipboard bidirectional" || { echo "ovf: shared clipboard not enabled"; exit 1; }
{ echo "SHA256($NAME.ovf)= $(sha256sum $NAME.ovf | cut -d' ' -f1)"; echo "SHA256($VMDK)= $(sha256sum $VMDK | cut -d' ' -f1)"; } > $NAME.mf
rm -f $NAME.ova
tar -cf $NAME.ova --format=ustar $NAME.ovf $VMDK $NAME.mf
sha256sum $NAME.ova > $NAME.ova.sha256
ls -la $NAME.ova $NAME.ova.sha256 $NAME.ovf $NAME.mf
echo "=== OVA done"
