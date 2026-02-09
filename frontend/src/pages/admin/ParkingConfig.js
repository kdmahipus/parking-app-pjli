import React, { useState, useEffect } from 'react';
import { configAPI, buildingsAPI } from '../../services/api';
import { Button } from '../../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../../components/ui/card';
import { Input } from '../../components/ui/input';
import { Label } from '../../components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../../components/ui/select';
import { toast } from 'sonner';
import { Settings, Clock, Calendar, Save, Building2 } from 'lucide-react';

const ParkingConfig = () => {
  const [buildings, setBuildings] = useState([]);
  const [selectedBuilding, setSelectedBuilding] = useState('');
  const [config, setConfig] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const [formData, setFormData] = useState({
    release_time: '06:00',
    default_start_time: '08:00',
    default_end_time: '18:00',
    booking_window_days: 7
  });

  useEffect(() => {
    fetchBuildings();
  }, []);

  useEffect(() => {
    if (selectedBuilding) {
      fetchConfig();
    }
  }, [selectedBuilding]);

  const fetchBuildings = async () => {
    try {
      const response = await buildingsAPI.getAll();
      setBuildings(response.data);
      if (response.data.length > 0) {
        setSelectedBuilding(response.data[0].id);
      }
    } catch (error) {
      toast.error('Failed to load buildings');
    } finally {
      setLoading(false);
    }
  };

  const fetchConfig = async () => {
    try {
      const response = await configAPI.get(selectedBuilding);
      setConfig(response.data);
      setFormData({
        release_time: response.data.release_time,
        default_start_time: response.data.default_start_time,
        default_end_time: response.data.default_end_time,
        booking_window_days: response.data.booking_window_days
      });
    } catch (error) {
      console.error('Failed to fetch config:', error);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await configAPI.save({
        building_id: selectedBuilding,
        ...formData
      });
      toast.success('Configuration saved successfully');
      fetchConfig();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to save configuration');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-[#1a2b4a]"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="parking-config-page">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-800">Parking Configuration</h1>
        <p className="text-gray-500">Configure parking release times and booking windows</p>
      </div>

      {/* Building Selector */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg flex items-center gap-2">
            <Building2 className="w-5 h-5 text-[#1a2b4a]" />
            Select Building
          </CardTitle>
          <CardDescription>Choose a building to configure its parking settings</CardDescription>
        </CardHeader>
        <CardContent>
          <Select value={selectedBuilding} onValueChange={setSelectedBuilding}>
            <SelectTrigger className="w-full md:w-80" data-testid="config-building-select">
              <SelectValue placeholder="Select building" />
            </SelectTrigger>
            <SelectContent>
              {buildings.map((building) => (
                <SelectItem key={building.id} value={building.id}>
                  {building.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </CardContent>
      </Card>

      {selectedBuilding && (
        <div className="grid gap-6 md:grid-cols-2">
          {/* Release Time Configuration */}
          <Card>
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2">
                <Clock className="w-5 h-5 text-[#1a2b4a]" />
                Parking Release Time
              </CardTitle>
              <CardDescription>
                Time when parking slots are released for booking each day
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <Label>Release Time</Label>
                <Input
                  type="time"
                  value={formData.release_time}
                  onChange={(e) => setFormData({ ...formData, release_time: e.target.value })}
                  data-testid="release-time-input"
                />
                <p className="text-xs text-gray-500">
                  Parking slots will be available for booking after this time
                </p>
              </div>
            </CardContent>
          </Card>

          {/* Default Hours Configuration */}
          <Card>
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2">
                <Settings className="w-5 h-5 text-[#1a2b4a]" />
                Default Parking Hours
              </CardTitle>
              <CardDescription>
                Default start and end times for reservations
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label>Start Time</Label>
                  <Input
                    type="time"
                    value={formData.default_start_time}
                    onChange={(e) => setFormData({ ...formData, default_start_time: e.target.value })}
                    data-testid="start-time-input"
                  />
                </div>
                <div className="space-y-2">
                  <Label>End Time</Label>
                  <Input
                    type="time"
                    value={formData.default_end_time}
                    onChange={(e) => setFormData({ ...formData, default_end_time: e.target.value })}
                    data-testid="end-time-input"
                  />
                </div>
              </div>
              <div className="bg-[#d63031]/20 rounded-lg p-3 text-sm">
                <p className="text-[#1a2b4a] font-medium">
                  Duration: {calculateHours(formData.default_start_time, formData.default_end_time)} hours
                </p>
              </div>
            </CardContent>
          </Card>

          {/* Booking Window Configuration */}
          <Card className="md:col-span-2">
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2">
                <Calendar className="w-5 h-5 text-[#1a2b4a]" />
                Booking Window
              </CardTitle>
              <CardDescription>
                How far in advance users can book parking
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2 max-w-xs">
                <Label>Advance Booking Days</Label>
                <Input
                  type="number"
                  min="1"
                  max="30"
                  value={formData.booking_window_days}
                  onChange={(e) => setFormData({ ...formData, booking_window_days: parseInt(e.target.value) || 7 })}
                  data-testid="booking-window-input"
                />
                <p className="text-xs text-gray-500">
                  Users can book parking up to {formData.booking_window_days} days in advance
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Save Button */}
      {selectedBuilding && (
        <div className="flex justify-end">
          <Button 
            onClick={handleSave}
            disabled={saving}
            className="bg-[#1a2b4a] hover:bg-[#0f1c33] text-white"
            data-testid="save-config-btn"
          >
            <Save className="w-4 h-4 mr-2" />
            {saving ? 'Saving...' : 'Save Configuration'}
          </Button>
        </div>
      )}
    </div>
  );
};

// Helper function to calculate hours between two times
const calculateHours = (start, end) => {
  const [startH, startM] = start.split(':').map(Number);
  const [endH, endM] = end.split(':').map(Number);
  const diff = (endH * 60 + endM) - (startH * 60 + startM);
  return Math.round(diff / 60 * 10) / 10;
};

export default ParkingConfig;
