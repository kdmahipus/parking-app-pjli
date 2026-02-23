import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useSearchParams, Link, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { buildingsAPI, slotsAPI, vehiclesAPI, reservationsAPI, configAPI, zonesAPI, authAPI, waitlistAPI } from '../services/api';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { Calendar } from '../components/ui/calendar';
import { Label } from '../components/ui/label';
import { Input } from '../components/ui/input';
import { Badge } from '../components/ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../components/ui/dialog';
import { toast } from 'sonner';
import { 
  ArrowLeft, Calendar as CalendarIcon, Car, Building2, 
  MapPin, Clock, Check, Home, Plus, User, AlertTriangle, Image, Shield, ListOrdered, Bell
} from 'lucide-react';
import { format, addDays } from 'date-fns';
import { cn } from '../lib/utils';
import { HelpTip } from '../components/ui/help-tip';

const API_URL = process.env.REACT_APP_BACKEND_URL || '';

const HOURS = Array.from({ length: 16 }, (_, i) => i + 6); // 6AM to 9PM

const HourlyTimeline = ({ slot, selectedHours, onToggleHour, isSelectable }) => {
  return (
    <div className="flex gap-px" data-testid={`timeline-${slot.id}`}>
      {slot.timeline?.map((block) => {
        const isSelected = selectedHours.includes(block.hour);
        const isBooked = block.booked;
        const canSelect = isSelectable && !isBooked;

        return (
          <button
            key={block.hour}
            onClick={() => canSelect && onToggleHour(block.hour)}
            disabled={!canSelect}
            className={cn(
              "h-7 flex-1 text-[9px] font-mono transition-all rounded-sm relative group",
              isBooked && "bg-gray-300 cursor-not-allowed",
              !isBooked && !isSelected && canSelect && "bg-emerald-100 hover:bg-emerald-200 cursor-pointer",
              !isBooked && !isSelected && !canSelect && "bg-emerald-50",
              isSelected && "bg-[#08263e] text-white",
            )}
            title={`${block.time} - ${isBooked ? 'Booked' : isSelected ? 'Selected' : 'Available'}`}
            data-testid={`hour-${slot.id}-${block.hour}`}
          >
            <span className="hidden sm:inline">{block.hour}</span>
          </button>
        );
      })}
    </div>
  );
};

const BookingPage = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const preselectedBuilding = searchParams.get('building');

  const [buildings, setBuildings] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [slots, setSlots] = useState([]);
  const [config, setConfig] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [allowedBuildingIds, setAllowedBuildingIds] = useState(null);
  const [freshUser, setFreshUser] = useState(null);

  // Waitlist state
  const [waitlistStatus, setWaitlistStatus] = useState(null);
  const [waitlistCount, setWaitlistCount] = useState(0);
  const [joiningWaitlist, setJoiningWaitlist] = useState(false);

  // Form state
  const [selectedBuilding, setSelectedBuilding] = useState(preselectedBuilding || '');
  const [selectedFloor, setSelectedFloor] = useState('');
  const [selectedDates, setSelectedDates] = useState([]);
  const [selectedSlot, setSelectedSlot] = useState(null);
  const [selectedHours, setSelectedHours] = useState([]);
  const [selectedVehicle, setSelectedVehicle] = useState('');
  const [reason, setReason] = useState('');
  const [vehicleDialogOpen, setVehicleDialogOpen] = useState(false);
  const [submittingVehicle, setSubmittingVehicle] = useState(false);
  const [newVehicle, setNewVehicle] = useState({ plate_number: '', make: '', model: '', color: '' });
  const [layoutImageOpen, setLayoutImageOpen] = useState(false);

  const userMainBuilding = freshUser?.main_building || user?.main_building;
  const userTags = freshUser?.tags || user?.tags || [];
  const isVip = userTags.includes('vip') || userTags.includes('group_head');
  const isExternalBooking = userMainBuilding && selectedBuilding && selectedBuilding !== userMainBuilding;

  const currentBuilding = buildings.find(b => b.id === selectedBuilding);
  const currentFloor = currentBuilding?.floors?.find(f => f.id === selectedFloor);

  const visibleBuildings = allowedBuildingIds
    ? buildings.filter(b => allowedBuildingIds.has(b.id))
    : buildings;

  // Compute selected time range from hours
  const startTime = selectedHours.length > 0 ? `${String(Math.min(...selectedHours)).padStart(2, '0')}:00` : '08:00';
  const endTime = selectedHours.length > 0 ? `${String(Math.max(...selectedHours) + 1).padStart(2, '0')}:00` : '18:00';

  // Check if all slots on the floor are fully booked
  const allSlotsFullyBooked = slots.length > 0 && slots.every(s => !s.is_available);
  const waitlistEnabled = config?.waitlist_enabled;

  useEffect(() => {
    fetchInitialData();
  }, []);

  useEffect(() => {
    if (selectedBuilding && selectedDates.length > 0) {
      fetchSlots();
      fetchConfig();
    }
  }, [selectedBuilding, selectedDates, selectedFloor]);

  useEffect(() => {
    if (selectedBuilding && selectedDates.length > 0 && config?.waitlist_enabled) {
      fetchWaitlistInfo();
    }
  }, [selectedBuilding, selectedDates, config]);

  const fetchInitialData = async (retryCount = 0) => {
    try {
      const [buildingsRes, vehiclesRes, zoneBuildingsRes, meRes] = await Promise.all([
        buildingsAPI.getAll(),
        vehiclesAPI.getAll(),
        zonesAPI.getUserBuildings().catch(() => ({ data: { building_ids: [], zones: [] } })),
        authAPI.getMe().catch(() => ({ data: null }))
      ]);

      const allBuildings = buildingsRes.data;
      const zoneData = zoneBuildingsRes.data;
      const hasZones = (zoneData.zones || []).length > 0;
      const freshProfile = meRes.data;
      if (freshProfile) setFreshUser(freshProfile);

      if (hasZones) {
        const zoneBuildingIds = zoneData.building_ids || [];
        if (zoneBuildingIds.length > 0) {
          setAllowedBuildingIds(new Set(zoneBuildingIds));
        }
      }

      setBuildings(allBuildings);
      setVehicles(vehiclesRes.data);

      if (vehiclesRes.data.length > 0) {
        setSelectedVehicle(vehiclesRes.data[0].id);
      }

      const mainBldg = freshProfile?.main_building || user?.main_building;
      const targetBuilding = preselectedBuilding || mainBldg;
      if (targetBuilding) {
        const building = allBuildings.find(b => b.id === targetBuilding);
        if (building) {
          setSelectedBuilding(targetBuilding);
          if (building.floors?.length > 0) {
            setSelectedFloor(building.floors[0].id);
          }
        }
      }
    } catch (error) {
      if (retryCount < 1 && error?.response?.status !== 403) {
        await new Promise(r => setTimeout(r, 800));
        return fetchInitialData(retryCount + 1);
      }
      if (error?.response?.status !== 401) {
        toast.error('Failed to load data');
      }
    } finally {
      setLoading(false);
    }
  };

  const fetchSlots = async () => {
    if (!selectedBuilding || selectedDates.length === 0) return;
    try {
      const dateStr = format(selectedDates[0], 'yyyy-MM-dd');
      const response = await slotsAPI.getAvailable(selectedBuilding, dateStr, selectedFloor || undefined);
      setSlots(response.data);
    } catch {
      // Slots fetch failed silently
    }
  };

  const fetchConfig = async () => {
    if (!selectedBuilding) return;
    try {
      const response = await configAPI.get(selectedBuilding);
      setConfig(response.data);
    } catch {
      // Config fetch failed
    }
  };

  const fetchWaitlistInfo = async () => {
    if (!selectedBuilding || selectedDates.length === 0) return;
    try {
      const dateStr = format(selectedDates[0], 'yyyy-MM-dd');
      const [statusRes, countRes] = await Promise.all([
        waitlistAPI.status(selectedBuilding, dateStr),
        waitlistAPI.count(selectedBuilding, dateStr),
      ]);
      setWaitlistStatus(statusRes.data);
      setWaitlistCount(countRes.data.count);
    } catch {
      // Waitlist info fetch failed
    }
  };

  const handleBuildingChange = (buildingId) => {
    setSelectedBuilding(buildingId);
    setSelectedFloor('');
    setSelectedSlot(null);
    setSelectedHours([]);
    setReason('');
    setWaitlistStatus(null);
    
    const building = buildings.find(b => b.id === buildingId);
    if (building?.floors?.length > 0) {
      setSelectedFloor(building.floors[0].id);
    }
  };

  const handleSlotClick = (slot) => {
    if (slot.is_available) {
      if (selectedSlot === slot.id) {
        setSelectedSlot(null);
        setSelectedHours([]);
      } else {
        setSelectedSlot(slot.id);
        setSelectedHours([]);
      }
    }
  };

  const handleToggleHour = useCallback((hour) => {
    setSelectedHours(prev => {
      if (prev.includes(hour)) {
        return prev.filter(h => h !== hour);
      }
      const newHours = [...prev, hour].sort((a, b) => a - b);
      // Ensure contiguous selection
      const min = Math.min(...newHours);
      const max = Math.max(...newHours);
      const contiguous = [];
      for (let h = min; h <= max; h++) {
        contiguous.push(h);
      }
      // Check that none of the contiguous hours are booked
      const currentSlot = slots.find(s => s.id === selectedSlot);
      if (currentSlot?.timeline) {
        const blocked = contiguous.some(h => {
          const block = currentSlot.timeline.find(t => t.hour === h);
          return block?.booked;
        });
        if (blocked) {
          toast.error('Cannot select across booked hours');
          return prev;
        }
      }
      return contiguous;
    });
  }, [slots, selectedSlot]);

  const handleDateSelect = (dates) => {
    if (!dates) { setSelectedDates([]); return; }
    
    const datesArray = Array.isArray(dates) ? dates : [dates];
    
    if (isExternalBooking && !isVip && datesArray.length > 1) {
      toast.error('External building booking is limited to a single day');
      return;
    }
    
    if (datesArray.length > 7) {
      toast.error('Maximum 7 days allowed per booking');
      return;
    }
    
    setSelectedDates(datesArray);
    setSelectedSlot(null);
    setSelectedHours([]);
  };

  const handleJoinWaitlist = async () => {
    if (!selectedBuilding || selectedDates.length === 0) return;
    setJoiningWaitlist(true);
    try {
      const dateStr = format(selectedDates[0], 'yyyy-MM-dd');
      await waitlistAPI.join({
        building_id: selectedBuilding,
        preferred_date: dateStr,
        preferred_start_time: config?.default_start_time || '08:00',
        preferred_end_time: config?.default_end_time || '18:00',
      });
      toast.success('You have been added to the waitlist! You will be notified when a slot opens up.');
      fetchWaitlistInfo();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to join waitlist');
    } finally {
      setJoiningWaitlist(false);
    }
  };

  const handleLeaveWaitlist = async () => {
    if (!waitlistStatus?.entry?.id) return;
    try {
      await waitlistAPI.leave(waitlistStatus.entry.id);
      toast.success('Removed from waitlist');
      fetchWaitlistInfo();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to leave waitlist');
    }
  };

  const handleSubmit = async () => {
    if (!selectedSlot || !selectedVehicle || selectedDates.length === 0) {
      toast.error('Please fill all required fields');
      return;
    }

    if (selectedHours.length === 0) {
      toast.error('Please select at least one hour on the timeline');
      return;
    }

    if (isExternalBooking && !isVip && !reason.trim()) {
      toast.error('A reason is required when booking outside your main building');
      return;
    }

    setSubmitting(true);
    try {
      const reservationData = {
        slot_id: selectedSlot,
        vehicle_id: selectedVehicle,
        dates: selectedDates.map(d => format(d, 'yyyy-MM-dd')),
        start_time: startTime,
        end_time: endTime,
        reason: isExternalBooking ? reason : null
      };

      const response = await reservationsAPI.create(reservationData);
      if (response.data.count && response.data.count > 1) {
        toast.success(`Created ${response.data.count} reservations!`);
      } else {
        toast.success('Parking spot reserved successfully!');
      }
      navigate('/reservations');
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to create reservation');
    } finally {
      setSubmitting(false);
    }
  };

  const handleAddVehicleInline = async (e) => {
    e.preventDefault();
    if (!newVehicle.plate_number) { toast.error('Plate number is required'); return; }
    setSubmittingVehicle(true);
    try {
      const res = await vehiclesAPI.create(newVehicle);
      toast.success('Vehicle added!');
      setVehicleDialogOpen(false);
      setNewVehicle({ plate_number: '', make: '', model: '', color: '' });
      const vehiclesRes = await vehiclesAPI.getAll();
      setVehicles(vehiclesRes.data);
      setSelectedVehicle(res.data.id);
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to add vehicle');
    } finally {
      setSubmittingVehicle(false);
    }
  };

  const groupSlotsByRow = () => {
    const floorSlots = selectedFloor 
      ? slots.filter(s => s.floor_id === selectedFloor)
      : slots;
    
    const rows = {};
    floorSlots.forEach(slot => {
      const row = slot.row || 0;
      if (!rows[row]) rows[row] = [];
      rows[row].push(slot);
    });
    
    return Object.entries(rows).sort(([a], [b]) => Number(a) - Number(b));
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-[#08263e]"></div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 pb-20 md:pb-8" data-testid="booking-page">
      {/* Header */}
      <header className="bg-[#08263e] text-white px-4 py-3 md:px-8">
        <div className="max-w-6xl mx-auto flex items-center gap-4">
          <Button 
            variant="ghost" 
            className="text-white hover:bg-white/20 p-2"
            onClick={() => navigate('/dashboard')}
            data-testid="back-btn"
          >
            <ArrowLeft className="w-5 h-5" />
          </Button>
          <Link to="/dashboard"><img src="/cl-logo.png" alt="Cebuana Lhuillier" className="h-8 w-auto brightness-0 invert cursor-pointer" /></Link>
          <div className="hidden md:block">
            <p className="text-xs text-white/70">Book Parking</p>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-6xl mx-auto px-4 py-6 md:px-8">
        <div className="grid lg:grid-cols-3 gap-6">
          {/* Left Column - Selection Form */}
          <div className="lg:col-span-1 space-y-4">
            {/* Building Selection */}
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base flex items-center gap-2">
                  <Building2 className="w-5 h-5 text-[#08263e]" />
                  Select Building
                </CardTitle>
              </CardHeader>
              <CardContent>
                <Select value={selectedBuilding} onValueChange={handleBuildingChange}>
                  <SelectTrigger data-testid="building-select">
                    <SelectValue placeholder="Choose a building" />
                  </SelectTrigger>
                  <SelectContent>
                    {visibleBuildings.map((building) => (
                      <SelectItem key={building.id} value={building.id}>
                        {building.name}
                        {building.id === userMainBuilding && ' (Main)'}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                {allowedBuildingIds && visibleBuildings.length === 0 && (
                  <p className="text-xs text-gray-500 mt-2">No buildings in your assigned zone. Contact your admin.</p>
                )}
                {isExternalBooking && !isVip && (
                  <div className="mt-3 p-2.5 bg-amber-50 border border-amber-200 rounded-lg">
                    <p className="text-xs text-amber-800 flex items-center gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                      External building: single-day booking only. Reason required.
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Floor Selection */}
            {currentBuilding && (
              <Card className="animate-fadeIn">
                <CardHeader className="pb-3">
                  <CardTitle className="text-base flex items-center gap-2">
                    <MapPin className="w-5 h-5 text-[#08263e]" />
                    Select Floor
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  <Select value={selectedFloor} onValueChange={(v) => { setSelectedFloor(v); setSelectedSlot(null); setSelectedHours([]); }}>
                    <SelectTrigger data-testid="floor-select">
                      <SelectValue placeholder="Choose a floor" />
                    </SelectTrigger>
                    <SelectContent>
                      {currentBuilding.floors?.map((floor) => (
                        <SelectItem key={floor.id} value={floor.id}>
                          {floor.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  {currentFloor?.layout_image_url && (
                    <Button
                      variant="outline"
                      size="sm"
                      className="w-full text-[#08263e]"
                      onClick={() => setLayoutImageOpen(true)}
                      data-testid="view-layout-btn"
                    >
                      <Image className="w-4 h-4 mr-2" />
                      View Floor Layout
                    </Button>
                  )}
                </CardContent>
              </Card>
            )}

            {/* Multi-Date Selection */}
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base flex items-center gap-2">
                  <CalendarIcon className="w-5 h-5 text-[#08263e]" />
                  Select Dates <HelpTip text="Select one or more dates for your booking." />
                  {selectedDates.length > 0 && (
                    <Badge variant="outline" className="ml-auto text-xs">{selectedDates.length} day{selectedDates.length > 1 ? 's' : ''}</Badge>
                  )}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <Calendar
                  mode={isExternalBooking && !isVip ? "single" : "multiple"}
                  selected={isExternalBooking && !isVip ? selectedDates[0] : selectedDates}
                  onSelect={(val) => {
                    if (isExternalBooking && !isVip) {
                      handleDateSelect(val ? [val] : []);
                    } else {
                      handleDateSelect(val || []);
                    }
                  }}
                  disabled={(date) => {
                    const today = new Date();
                    today.setHours(0, 0, 0, 0);
                    return date < today || date > addDays(new Date(), config?.booking_window_days || 7);
                  }}
                  className="rounded-md border"
                  data-testid="date-calendar"
                />
                {selectedDates.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1">
                    {selectedDates.map((d, i) => (
                      <Badge key={i} variant="secondary" className="text-xs">
                        {format(d, 'MMM dd')}
                      </Badge>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Vehicle Selection */}
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base flex items-center gap-2">
                  <Car className="w-5 h-5 text-[#08263e]" />
                  Select Vehicle
                </CardTitle>
              </CardHeader>
              <CardContent>
                {vehicles.length === 0 ? (
                  <div className="text-center py-4 space-y-3">
                    <div className="w-14 h-14 mx-auto bg-[#08263e]/10 rounded-full flex items-center justify-center">
                      <Car className="w-7 h-7 text-[#08263e]" />
                    </div>
                    <div>
                      <p className="text-sm font-medium text-gray-700">No vehicles registered</p>
                      <p className="text-xs text-gray-500 mt-1">Add a vehicle to continue booking</p>
                    </div>
                    <Button 
                      className="bg-[#ec474e] hover:bg-[#d63a41] text-white rounded-full w-full"
                      onClick={() => setVehicleDialogOpen(true)}
                      data-testid="booking-add-vehicle-btn"
                    >
                      <Plus className="w-4 h-4 mr-2" />
                      Add Vehicle
                    </Button>
                  </div>
                ) : (
                  <div className="space-y-3">
                    <Select value={selectedVehicle} onValueChange={setSelectedVehicle}>
                      <SelectTrigger data-testid="vehicle-select">
                        <SelectValue placeholder="Choose a vehicle" />
                      </SelectTrigger>
                      <SelectContent>
                        {vehicles.map((vehicle) => (
                          <SelectItem key={vehicle.id} value={vehicle.id}>
                            {vehicle.plate_number} - {vehicle.make} {vehicle.model}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <Button 
                      variant="ghost" 
                      size="sm" 
                      className="w-full text-[#08263e] hover:bg-[#08263e]/5 text-xs"
                      onClick={() => setVehicleDialogOpen(true)}
                      data-testid="booking-add-another-vehicle-btn"
                    >
                      <Plus className="w-3 h-3 mr-1" />
                      Add another vehicle
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Reason for External Booking */}
            {isExternalBooking && !isVip && (
              <Card className="animate-fadeIn border-amber-200">
                <CardHeader className="pb-3">
                  <CardTitle className="text-base flex items-center gap-2 text-amber-800">
                    <AlertTriangle className="w-5 h-5" />
                    Reason for External Booking
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <textarea
                    className="w-full border rounded-md p-3 text-sm min-h-[80px] focus:outline-none focus:ring-2 focus:ring-[#08263e] resize-none"
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="Please provide a reason for booking outside your main building..."
                    data-testid="external-reason-input"
                  />
                </CardContent>
              </Card>
            )}
          </div>

          {/* Right Column - Parking Map & Timeline */}
          <div className="lg:col-span-2">
            <Card className="h-full">
              <CardHeader>
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <CardTitle className="text-lg">
                    {currentBuilding ? `${currentBuilding.name} - Parking Map` : 'Select a Building'}
                  </CardTitle>
                  <div className="flex items-center gap-3 text-xs flex-wrap">
                    <div className="flex items-center gap-1">
                      <div className="w-4 h-4 bg-emerald-100 border border-emerald-300 rounded-sm"></div>
                      <span>Available</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <div className="w-4 h-4 bg-gray-300 rounded-sm"></div>
                      <span>Booked</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <div className="w-4 h-4 bg-[#08263e] rounded-sm"></div>
                      <span>Selected</span>
                    </div>
                    {slots.length > 0 && slots[0].is_dedicated_policy && (
                      <div className="flex items-center gap-1">
                        <div className="w-4 h-4 bg-indigo-50 border-2 border-indigo-400 rounded-sm"></div>
                        <span>Your Slot</span>
                      </div>
                    )}
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                {!selectedBuilding ? (
                  <div className="flex flex-col items-center justify-center h-64 text-gray-400">
                    <Building2 className="w-16 h-16 mb-4" />
                    <p>Select a building to view parking slots</p>
                  </div>
                ) : selectedDates.length === 0 ? (
                  <div className="flex flex-col items-center justify-center h-64 text-gray-400">
                    <CalendarIcon className="w-16 h-16 mb-4" />
                    <p>Select at least one date to view available slots</p>
                  </div>
                ) : slots.length === 0 ? (
                  <div className="flex flex-col items-center justify-center h-64 text-gray-400">
                    <Car className="w-16 h-16 mb-4" />
                    <p>No parking slots found</p>
                  </div>
                ) : (
                  <div className="space-y-4">
                    {/* Dedicated slot policy info banner */}
                    {slots.length > 0 && slots[0].is_dedicated_policy && (
                      <div className="p-3 bg-indigo-50 border border-indigo-200 rounded-lg" data-testid="dedicated-policy-banner">
                        <p className="text-xs font-medium text-indigo-800 flex items-center gap-1.5">
                          <Shield className="w-3.5 h-3.5 shrink-0" />
                          Dedicated Slot Policy Active
                          {slots[0].is_open_floor && <span className="ml-1 text-emerald-700 font-normal">- Open parking floor</span>}
                          {!slots[0].is_open_floor && <span className="ml-1 font-normal">- You can only book your assigned slot</span>}
                        </p>
                      </div>
                    )}

                    {/* Waitlist Banner */}
                    {allSlotsFullyBooked && waitlistEnabled && (
                      <div className="p-4 bg-blue-50 border border-blue-200 rounded-lg" data-testid="waitlist-banner">
                        <div className="flex items-start gap-3">
                          <ListOrdered className="w-5 h-5 text-blue-600 shrink-0 mt-0.5" />
                          <div className="flex-1">
                            <p className="text-sm font-medium text-blue-800">All slots are fully booked for this date</p>
                            <p className="text-xs text-blue-600 mt-1">
                              {waitlistCount > 0 
                                ? `${waitlistCount} user${waitlistCount > 1 ? 's' : ''} currently on the waitlist.`
                                : 'Be the first to join the waitlist!'}
                              {' '}You'll be notified when a slot becomes available.
                            </p>
                            <div className="mt-3">
                              {waitlistStatus?.on_waitlist ? (
                                <div className="flex items-center gap-3">
                                  <Badge className="bg-blue-100 text-blue-800 border-blue-300">
                                    <Bell className="w-3 h-3 mr-1" />
                                    On Waitlist (Position #{waitlistStatus.entry?.position})
                                  </Badge>
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    className="text-red-600 border-red-200 hover:bg-red-50"
                                    onClick={handleLeaveWaitlist}
                                    data-testid="leave-waitlist-btn"
                                  >
                                    Leave Waitlist
                                  </Button>
                                </div>
                              ) : (
                                <Button
                                  onClick={handleJoinWaitlist}
                                  disabled={joiningWaitlist}
                                  className="bg-blue-600 hover:bg-blue-700 text-white"
                                  data-testid="join-waitlist-btn"
                                >
                                  <ListOrdered className="w-4 h-4 mr-2" />
                                  {joiningWaitlist ? 'Joining...' : 'Join Waitlist'}
                                </Button>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>
                    )}

                    {/* Hour labels */}
                    <div className="bg-gray-50 rounded-lg p-4">
                      <div className="flex items-center mb-3">
                        <div className="w-24 shrink-0"></div>
                        <div className="w-16 shrink-0"></div>
                        <div className="flex-1 flex gap-px">
                          {HOURS.map(h => (
                            <div key={h} className="flex-1 text-center text-[9px] text-gray-500 font-mono">
                              {h}
                            </div>
                          ))}
                        </div>
                      </div>

                      {/* Slot rows with timelines */}
                      <div className="space-y-1.5" data-testid="parking-map">
                        {groupSlotsByRow().map(([rowNum, rowSlots]) => (
                          <React.Fragment key={rowNum}>
                            {rowSlots.map((slot) => {
                              const isAssigned = slot.is_user_assigned;
                              const isRestricted = slot.restriction_reason === 'not_assigned';
                              const isSelected = selectedSlot === slot.id;

                              return (
                                <div key={slot.id} className="flex items-center gap-1 group">
                                  <button
                                    onClick={() => handleSlotClick(slot)}
                                    disabled={!slot.is_available}
                                    className={cn(
                                      "w-24 shrink-0 py-1.5 px-2 rounded text-left transition-all",
                                      slot.is_available && !isSelected && "hover:bg-[#08263e]/5 cursor-pointer",
                                      isSelected && "bg-[#08263e] text-white",
                                      !slot.is_available && "opacity-50 cursor-not-allowed",
                                      isAssigned && slot.is_available && !isSelected && "bg-indigo-50 border border-indigo-300",
                                      isRestricted && "bg-orange-50 opacity-60",
                                    )}
                                    title={isAssigned ? 'Your assigned slot' : isRestricted ? 'Not your assigned slot' : slot.label}
                                    data-testid={`slot-${slot.id}`}
                                  >
                                    <span className="font-mono text-xs font-bold">{slot.label}</span>
                                    {isAssigned && !isSelected && (
                                      <span className="block text-[8px] text-indigo-600 font-medium leading-tight">YOURS</span>
                                    )}
                                  </button>
                                  <div className="w-16 shrink-0 text-center">
                                    <span className={cn(
                                      "text-[10px] font-medium px-1.5 py-0.5 rounded-full",
                                      slot.available_hours > 8 && "bg-emerald-100 text-emerald-700",
                                      slot.available_hours > 0 && slot.available_hours <= 8 && "bg-amber-100 text-amber-700",
                                      slot.available_hours === 0 && "bg-gray-200 text-gray-500",
                                    )}>
                                      {slot.available_hours}h free
                                    </span>
                                  </div>
                                  <div className="flex-1">
                                    <HourlyTimeline
                                      slot={slot}
                                      selectedHours={isSelected ? selectedHours : []}
                                      onToggleHour={handleToggleHour}
                                      isSelectable={isSelected}
                                    />
                                  </div>
                                </div>
                              );
                            })}
                          </React.Fragment>
                        ))}
                      </div>
                    </div>

                    {/* Selected slot summary & booking */}
                    {selectedSlot && selectedHours.length > 0 && (
                      <div className="bg-[#08263e]/5 border border-[#08263e]/20 rounded-lg p-4 animate-fadeIn" data-testid="booking-summary">
                        <div className="flex items-center justify-between flex-wrap gap-4">
                          <div>
                            <p className="text-sm text-gray-500">Selected</p>
                            <p className="font-bold text-lg text-[#08263e]">
                              {slots.find(s => s.id === selectedSlot)?.label}
                            </p>
                            <p className="text-xs text-gray-500 mt-1">
                              <Clock className="w-3 h-3 inline mr-1" />
                              {startTime} - {endTime} ({selectedHours.length}h) &middot; {selectedDates.length} day{selectedDates.length > 1 ? 's' : ''}
                            </p>
                          </div>
                          <Button
                            onClick={handleSubmit}
                            disabled={submitting || !selectedVehicle}
                            className="bg-[#08263e] hover:bg-[#051a2d] text-white rounded-full px-6"
                            data-testid="confirm-booking-btn"
                          >
                            {submitting ? 'Booking...' : 'Confirm Booking'}
                          </Button>
                        </div>
                      </div>
                    )}

                    {selectedSlot && selectedHours.length === 0 && (
                      <div className="text-center py-4 text-gray-400 text-sm">
                        <Clock className="w-6 h-6 mx-auto mb-2" />
                        Click on the green hours in the timeline to select your booking time
                      </div>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      </main>

      {/* Add Vehicle Dialog */}
      <Dialog open={vehicleDialogOpen} onOpenChange={setVehicleDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Your Vehicle</DialogTitle>
          </DialogHeader>
          <p className="text-sm text-gray-500 -mt-2">Register your vehicle to continue with booking.</p>
          <form onSubmit={handleAddVehicleInline} className="space-y-4 mt-2">
            <div className="space-y-2">
              <Label htmlFor="bp_plate">Plate Number *</Label>
              <Input id="bp_plate" placeholder="ABC 1234" value={newVehicle.plate_number} onChange={(e) => setNewVehicle({ ...newVehicle, plate_number: e.target.value.toUpperCase() })} required className="font-mono uppercase" data-testid="booking-vehicle-plate-input" />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="bp_make">Make</Label>
                <Input id="bp_make" placeholder="Toyota" value={newVehicle.make} onChange={(e) => setNewVehicle({ ...newVehicle, make: e.target.value })} data-testid="booking-vehicle-make-input" />
              </div>
              <div className="space-y-2">
                <Label htmlFor="bp_model">Model</Label>
                <Input id="bp_model" placeholder="Vios" value={newVehicle.model} onChange={(e) => setNewVehicle({ ...newVehicle, model: e.target.value })} data-testid="booking-vehicle-model-input" />
              </div>
            </div>
            <div className="space-y-2">
              <Label htmlFor="bp_color">Color</Label>
              <Input id="bp_color" placeholder="White" value={newVehicle.color} onChange={(e) => setNewVehicle({ ...newVehicle, color: e.target.value })} data-testid="booking-vehicle-color-input" />
            </div>
            <div className="flex gap-3 pt-2">
              <Button type="button" variant="outline" className="flex-1" onClick={() => setVehicleDialogOpen(false)}>Cancel</Button>
              <Button type="submit" className="flex-1 bg-[#08263e] hover:bg-[#051a2d] text-white" disabled={submittingVehicle} data-testid="booking-save-vehicle-btn">
                {submittingVehicle ? 'Saving...' : 'Save & Continue'}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Floor Layout Image Dialog */}
      <Dialog open={layoutImageOpen} onOpenChange={setLayoutImageOpen}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>{currentFloor?.label} - Floor Layout</DialogTitle>
          </DialogHeader>
          {currentFloor?.layout_image_url && (
            <img 
              src={`${API_URL}${currentFloor.layout_image_url}`}
              alt={`${currentFloor.label} layout`}
              className="w-full rounded-lg"
              data-testid="floor-layout-image"
            />
          )}
        </DialogContent>
      </Dialog>

      {/* Mobile Bottom Navigation */}
      <nav className="mobile-nav">
        <Link to="/dashboard" className={`mobile-nav-item ${location.pathname === '/dashboard' ? 'active' : ''}`}>
          <Home className="w-5 h-5" />
          <span className="text-xs">Home</span>
        </Link>
        <Link to="/book" className={`mobile-nav-item ${location.pathname === '/book' ? 'active' : ''}`}>
          <Plus className="w-5 h-5" />
          <span className="text-xs">Book</span>
        </Link>
        <Link to="/reservations" className={`mobile-nav-item ${location.pathname === '/reservations' ? 'active' : ''}`}>
          <CalendarIcon className="w-5 h-5" />
          <span className="text-xs">Bookings</span>
        </Link>
        <Link to="/vehicles" className={`mobile-nav-item ${location.pathname === '/vehicles' ? 'active' : ''}`}>
          <Car className="w-5 h-5" />
          <span className="text-xs">Vehicles</span>
        </Link>
        <Link to="/profile" className={`mobile-nav-item ${location.pathname === '/profile' ? 'active' : ''}`}>
          <User className="w-5 h-5" />
          <span className="text-xs">Profile</span>
        </Link>
      </nav>
    </div>
  );
};

export default BookingPage;
