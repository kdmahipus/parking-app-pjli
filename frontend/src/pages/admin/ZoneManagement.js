import React, { useState, useEffect } from 'react';
import { zonesAPI, usersAPI, buildingsAPI } from '../../services/api';
import { Button } from '../../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../../components/ui/card';
import { Input } from '../../components/ui/input';
import { Label } from '../../components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../../components/ui/select';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '../../components/ui/dialog';
import { toast } from 'sonner';
import { Plus, MapPinned, Trash2, Smartphone, Users } from 'lucide-react';
import { Badge } from '../../components/ui/badge';

const ZoneManagement = () => {
  const [zones, setZones] = useState([]);
  const [users, setUsers] = useState([]);
  const [buildings, setBuildings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const [newZone, setNewZone] = useState({
    name: '',
    building_id: '',
    device_id: '',
    assigned_users: []
  });

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [zonesRes, usersRes, buildingsRes] = await Promise.all([
        zonesAPI.getAll(),
        usersAPI.getAll(),
        buildingsAPI.getAll()
      ]);
      setZones(zonesRes.data);
      setUsers(usersRes.data.filter(u => u.role === 'user'));
      setBuildings(buildingsRes.data);
    } catch (error) {
      toast.error('Failed to load data');
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await zonesAPI.create(newZone);
      toast.success('Zone created successfully');
      setDialogOpen(false);
      setNewZone({ name: '', building_id: '', device_id: '', assigned_users: [] });
      fetchData();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to create zone');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (zoneId) => {
    if (!window.confirm('Are you sure you want to delete this zone?')) return;
    
    try {
      await zonesAPI.delete(zoneId);
      toast.success('Zone deleted');
      fetchData();
    } catch (error) {
      toast.error('Failed to delete zone');
    }
  };

  const getBuildingName = (buildingId) => {
    return buildings.find(b => b.id === buildingId)?.name || 'Unknown';
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-[#1a2b4a]"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="zone-management-page">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-800">Zone Management</h1>
          <p className="text-gray-500">Map devices to parking zones and users</p>
        </div>
        
        <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
          <DialogTrigger asChild>
            <Button className="bg-[#1a2b4a] hover:bg-[#0f1c33] text-white" data-testid="add-zone-btn">
              <Plus className="w-4 h-4 mr-2" />
              Create Zone
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Create New Zone</DialogTitle>
            </DialogHeader>
            <form onSubmit={handleCreate} className="space-y-4 mt-4">
              <div className="space-y-2">
                <Label>Zone Name *</Label>
                <Input
                  value={newZone.name}
                  onChange={(e) => setNewZone({ ...newZone, name: e.target.value })}
                  placeholder="e.g., Executive Parking"
                  required
                  data-testid="zone-name-input"
                />
              </div>
              
              <div className="space-y-2">
                <Label>Building *</Label>
                <Select 
                  value={newZone.building_id} 
                  onValueChange={(value) => setNewZone({ ...newZone, building_id: value })}
                >
                  <SelectTrigger data-testid="zone-building-select">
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
              </div>
              
              <div className="space-y-2">
                <Label>Device ID (Optional)</Label>
                <Input
                  value={newZone.device_id}
                  onChange={(e) => setNewZone({ ...newZone, device_id: e.target.value })}
                  placeholder="e.g., DEVICE-001"
                  data-testid="zone-device-input"
                />
                <p className="text-xs text-gray-500">Enter the device identifier for access control</p>
              </div>
              
              <div className="space-y-2">
                <Label>Assigned Users</Label>
                <Select 
                  value={newZone.assigned_users[0] || ''} 
                  onValueChange={(value) => setNewZone({ ...newZone, assigned_users: value ? [value] : [] })}
                >
                  <SelectTrigger data-testid="zone-user-select">
                    <SelectValue placeholder="Select user (optional)" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="">None</SelectItem>
                    {users.map((user) => (
                      <SelectItem key={user.id} value={user.id}>
                        {user.first_name} {user.last_name} ({user.email})
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              
              <div className="flex gap-3 pt-4">
                <Button type="button" variant="outline" className="flex-1" onClick={() => setDialogOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" className="flex-1 bg-[#1a2b4a] hover:bg-[#0f1c33] text-white" disabled={submitting} data-testid="save-zone-btn">
                  {submitting ? 'Creating...' : 'Create Zone'}
                </Button>
              </div>
            </form>
          </DialogContent>
        </Dialog>
      </div>

      {/* Zones Grid */}
      {zones.length === 0 ? (
        <Card className="border-dashed border-2 border-gray-200">
          <CardContent className="p-12 text-center">
            <MapPinned className="w-16 h-16 mx-auto text-gray-300 mb-4" />
            <h3 className="text-lg font-semibold text-gray-600 mb-2">No Zones Configured</h3>
            <p className="text-gray-500 mb-4">Create zones to manage device-user mappings</p>
            <Button 
              className="bg-[#1a2b4a] hover:bg-[#0f1c33] text-white"
              onClick={() => setDialogOpen(true)}
            >
              <Plus className="w-4 h-4 mr-2" />
              Create Zone
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {zones.map((zone) => (
            <Card key={zone.id} className="overflow-hidden" data-testid={`zone-card-${zone.id}`}>
              <CardHeader className="pb-3">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 bg-[#1a2b4a]/10 rounded-lg flex items-center justify-center">
                      <MapPinned className="w-5 h-5 text-[#1a2b4a]" />
                    </div>
                    <div>
                      <CardTitle className="text-lg">{zone.name}</CardTitle>
                      <p className="text-sm text-gray-500">{getBuildingName(zone.building_id)}</p>
                    </div>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-gray-400 hover:text-red-500"
                    onClick={() => handleDelete(zone.id)}
                    data-testid={`delete-zone-${zone.id}`}
                  >
                    <Trash2 className="w-4 h-4" />
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                {zone.device_id && (
                  <div className="flex items-center gap-2 text-sm">
                    <Smartphone className="w-4 h-4 text-gray-400" />
                    <span className="font-mono text-gray-600">{zone.device_id}</span>
                  </div>
                )}
                
                <div className="flex items-center gap-2">
                  <Users className="w-4 h-4 text-gray-400" />
                  <span className="text-sm text-gray-600">
                    {zone.assigned_users?.length || 0} assigned users
                  </span>
                </div>
                
                {zone.assigned_users?.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {zone.assigned_users.slice(0, 3).map((userId) => {
                      const user = users.find(u => u.id === userId);
                      return user ? (
                        <Badge key={userId} variant="outline" className="text-xs">
                          {user.first_name}
                        </Badge>
                      ) : null;
                    })}
                    {zone.assigned_users.length > 3 && (
                      <Badge variant="outline" className="text-xs">
                        +{zone.assigned_users.length - 3} more
                      </Badge>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export default ZoneManagement;
