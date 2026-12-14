#pragma once
#include <stdint.h>

// H175: 5-1/5-2 and 3-25. These are Status words, never Internal SP (0x2002).
enum class OmronStop { None, Sensor, Lba, Alarm, ProgramEnd, ControllerStop };

constexpr OmronStop omronStopReason(uint16_t low, uint16_t high, uint16_t alarm1Type,
                                   bool programArmed) {
  return (low & 0x00D4) ? OmronStop::Sensor // A/D, remote SP, input, potentiometer errors
       : ((low & 0x1000) && alarm1Type == 12) ? OmronStop::Lba
       : ((low & 0x7C09) || (high & 0x9000)) ? OmronStop::Alarm // Alarms, HB, HS, overcurrent
       : (programArmed && (low & 0x8000)) ? OmronStop::ProgramEnd
       : (programArmed && (high & 0x0100)) ? OmronStop::ControllerStop
       : OmronStop::None;
}

static_assert(omronStopReason(0x0100, 0x0A00, 12, true) == OmronStop::None,
              "Heating output must not cause a stop");
static_assert(omronStopReason(0x1000, 0, 12, false) == OmronStop::Lba,
              "LBA is Alarm 1 (bit 12), with type 12");
static_assert(omronStopReason(0x2000, 0, 12, true) == OmronStop::Alarm,
              "Alarm 2 must not be labelled LBA");
static_assert(omronStopReason(0x1000, 0, 2, true) == OmronStop::Alarm,
              "A temperature alarm is not LBA");
static_assert(omronStopReason(0x8000, 0, 12, false) == OmronStop::None,
              "Previous program end must not cancel a pending start");
static_assert(omronStopReason(0x8000, 0, 12, true) == OmronStop::ProgramEnd,
              "Current program end must stop the session");
static_assert(omronStopReason(0x0040, 0, 12, true) == OmronStop::Sensor,
              "Input errors must fail safe");
static_assert(omronStopReason(0, 0x0100, 12, true) == OmronStop::ControllerStop,
              "Controller STOP must be reported");
static_assert(omronStopReason(0x9000, 0, 12, true) == OmronStop::Lba,
              "LBA must take priority over program completion");
static_assert(omronStopReason(0x0200, 0x0A00, 12, true) == OmronStop::None,
              "Cooling output is not an alarm");
static_assert(omronStopReason(0, 0x1000, 12, true) == OmronStop::Alarm,
              "CT2 overcurrent must fail safe");
