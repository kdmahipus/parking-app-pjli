import React, { useState, useEffect } from 'react';
import { zonesAPI, usersAPI, buildingsAPI } from '../../services/api';
import { Button } from '../../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../../components/ui/card';
import { Input } from '../../components/ui/input';
import { Label } from '../../components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../../components/ui/select';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../../components/ui/dialog';
import { Badge } from '../../components/ui/badge';
import { Checkbox } from '../../components/ui/checkbox';
import { toast } from 'sonner';
import { 
  Plus, MapPinned, Trash2, Smartphone, Users, Edit,
  Building2, Search, X, UserCheck, UserX, Shield
} from 'lucide-react';

const ZoneManagement = () => {
  const [zones, setZones] = useState([]);
  const [users, setUsers] = useState([]);
  const [buildings, setBuildings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingZone, setEditingZone] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [userSearch, setUserSearch] = useState('');

  const [form, setForm] = useState({
    name: '',
    building_id: '',
    device_id: '',
    assigned_users: []
  });

  useEffect(() => { fetchData(); }, []);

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

  const openCreateDialog = () => {
    setEditingZone(null);
    setForm({ name: '', building_id: '', device_id: '', assigned_users: [] });
    setUserSearch('');
    setDialogOpen(true);
  };

  const openEditDialog = (zone) => {
    setEditingZone(zone);
    setForm({
      name: zone.name,
      building_id: zone.building_id,
      device_id: zone.device_id || '',
      assigned_users: [...(zone.assigned_users || [])]
    });
    setUserSearch('');
    setDialogOpen(true);
  };

  const toggleUser = (userId) => {
    setForm(prev => ({
      ...prev,
      assigned_users: prev.assigned_users.includes(userId)
        ? prev.assigned_users.filter(id => id !== userId)
        : [...prev.assigned_users, userId]
    }));
  };

  const selectAllFiltered = () => {
    const filtered = getFilteredUsers();
    const allIds = filtered.map(u => u.id);
    const currentSet = new Set(form.assigned_users);
    const allSelected = allIds.every(id => currentSet.has(id));
    if (allSelected) {
      setForm(prev => ({ ...prev, assigned_users: prev.assigned_users.filter(id => !allIds.includes(id)) }));
    } else {
      setForm(prev => ({ ...prev, assigned_users: [...new Set([...prev.assigned_users, ...allIds])] }));
    }
  };

  const getFilteredUsers = () => {
    if (!userSearch) return users;
    const term = userSearch.toLowerCase();
    return users.filter(u =>
      u.first_name.toLowerCase().includes(term) ||
      u.last_name.toLowerCase().includes(term) ||
      u.email.toLowerCase().includes(term) ||
      (u.company || '').toLowerCase().includes(term)
    );
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.name || !form.building_id) {
      toast.error('Name and building are required');
      return;
    }
    setSubmitting(true);
    try {
      if (editingZone) {
        await zonesAPI.update(editingZone.id, form);
        toast.success('Zone updated');
      } else {
        await zonesAPI.create(form);
        toast.success('Zone created');
      }
      setDialogOpen(false);
      fetchData();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to save zone');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (zoneId) => {
    if (!window.confirm('Delete this zone? Users will lose access to this building.')) return;
    try {
      await zonesAPI.delete(zoneId);
      toast.success('Zone deleted');
      fetchData();
    } catch (error) {
      toast.error('Failed to delete zone');
    }
  };

  const getBuildingName = (buildingId) => buildings.find(b => b.id === buildingId)?.name || 'Unknown';
  const getUserName = (userId) => {
    const u = users.find(u => u.id === userId);
    return u ? `${u.first_name} ${u.last_name}` : 'Unknown';
  };

  // Compute user → building assignment summary
  const getUserBuildingMap = () => {
    const map = {};
    zones.forEach(z => {
      (z.assigned_users || []).forEach(uid => {
        if (!map[uid]) map[uid] = new Set();
        map[uid].add(z.building_id);
      });
    });
    return map;
  };

  const userBuildingMap = getUserBuildingMap();
  const assignedUserCount = Object.keys(userBuildingMap).length;
  const unassignedUsers = users.filter(u => !userBuildingMap[u.id]);

  const filteredUsers = getFilteredUsers();

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-[#1a2b4a]"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="zone-management-page">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-800">Zone Management</h1>
          <p className="text-gray-500">Assign users to buildings and manage access zones</p>
        </div>
        <Button className="bg-[#1a2b4a] hover:bg-[#0f1c33] text-white" onClick={openCreateDialog} data-testid="add-zone-btn">
          <Plus className="w-4 h-4 mr-2" /> Create Zone
        </Button>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Card><CardContent className="p-4 text-center">
          <p className="text-sm text-gray-500">Total Zones</p>
          <p className="text-2xl font-bold text-[#1a2b4a]" data-testid="stat-zones">{zones.length}</p>
        </CardContent></Card>
        <Card><CardContent className="p-4 text-center">
          <p className="text-sm text-gray-500">Buildings with Zones</p>
          <p className="text-2xl font-bold text-[#1a2b4a]">{new Set(zones.map(z => z.building_id)).size}</p>
        </CardContent></Card>
        <Card><CardContent className="p-4 text-center">
          <p className="text-sm text-green-600">Assigned Users</p>
          <p className="text-2xl font-bold text-green-600">{assignedUserCount}</p>
        </CardContent></Card>
        <Card><CardContent className="p-4 text-center">
          <p className="text-sm text-orange-600">Unassigned Users</p>
          <p className="text-2xl font-bold text-orange-600" data-testid="stat-unassigned">{unassignedUsers.length}</p>
        </CardContent></Card>
      </div>

      {/* Unassigned Users Warning */}
      {unassignedUsers.length > 0 && (
        <Card className="border-orange-200 bg-orange-50/50">
          <CardContent className="p-4">
            <div className="flex items-start gap-3">
              <Shield className="w-5 h-5 text-orange-500 mt-0.5 shrink-0" />
              <div>
                <p className="font-medium text-gray-800 text-sm">
                  {unassignedUsers.length} user{unassignedUsers.length > 1 ? 's' : ''} not assigned to any zone
                </p>
                <p className="text-xs text-gray-500 mt-1">
                  These users can book in buildings that have no zones configured. Once zones are added to a building, only assigned users can book there.
                </p>
                <div className="flex flex-wrap gap-1 mt-2">
                  {unassignedUsers.slice(0, 5).map(u => (
                    <Badge key={u.id} variant="outline" className="text-xs bg-white">
                      {u.first_name} {u.last_name}
                    </Badge>
                  ))}
                  {unassignedUsers.length > 5 && (
                    <Badge variant="outline" className="text-xs bg-white">+{unassignedUsers.length - 5} more</Badge>
                  )}
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Zone Cards */}
      {zones.length === 0 ? (
        <Card className="border-dashed border-2 border-gray-200">
          <CardContent className="p-12 text-center">
            <MapPinned className="w-16 h-16 mx-auto text-gray-300 mb-4" />
            <h3 className="text-lg font-semibold text-gray-600 mb-2">No Zones Configured</h3>
            <p className="text-gray-500 mb-1">Zones let you control which users can book in which buildings.</p>
            <p className="text-sm text-gray-400 mb-4">Without zones, all users can book in all buildings.</p>
            <Button className="bg-[#1a2b4a] hover:bg-[#0f1c33] text-white" onClick={openCreateDialog}>
              <Plus className="w-4 h-4 mr-2" /> Create First Zone
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {zones.map((zone) => (
            <Card key={zone.id} className="overflow-hidden" data-testid={`zone-card-${zone.id}`}>
              <CardHeader className="pb-3 bg-gradient-to-r from-[#1a2b4a] to-[#2d4a7a] text-white">
                <div className="flex items-start justify-between">
                  <div>
                    <CardTitle className="text-base">{zone.name}</CardTitle>
                    <p className="text-white/70 text-xs flex items-center gap-1 mt-1">
                      <Building2 className="w-3 h-3" /> {getBuildingName(zone.building_id)}
                    </p>
                  </div>
                  <div className="flex gap-1">
                    <Button variant="ghost" size="sm" className="h-7 w-7 p-0 text-white/70 hover:text-white hover:bg-white/20"
                      onClick={() => openEditDialog(zone)} data-testid={`edit-zone-${zone.id}`}>
                      <Edit className="w-3.5 h-3.5" />
                    </Button>
                    <Button variant="ghost" size="sm" className="h-7 w-7 p-0 text-white/70 hover:text-red-300 hover:bg-red-500/20"
                      onClick={() => handleDelete(zone.id)} data-testid={`delete-zone-${zone.id}`}>
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
                  </div>
                </div>
              </CardHeader>
              <CardContent className="p-4 space-y-3">
                {zone.device_id && (
                  <div className="flex items-center gap-2 text-sm text-gray-600">
                    <Smartphone className="w-4 h-4 text-gray-400" />
                    <span className="font-mono">{zone.device_id}</span>
                  </div>
                )}
                <div className="flex items-center gap-2 text-sm text-gray-600">
                  <Users className="w-4 h-4 text-gray-400" />
                  <span>{zone.assigned_users?.length || 0} users assigned</span>
                </div>
                {zone.assigned_users?.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {zone.assigned_users.map((userId) => (
                      <Badge key={userId} variant="outline" className="text-xs" data-testid={`zone-user-badge-${userId}`}>
                        <UserCheck className="w-3 h-3 mr-1 text-green-500" />
                        {getUserName(userId)}
                      </Badge>
                    ))}
                  </div>
                )}
                {(!zone.assigned_users || zone.assigned_users.length === 0) && (
                  <p className="text-xs text-gray-400 italic">No users assigned yet — click edit to assign</p>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Create/Edit Dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{editingZone ? 'Edit Zone' : 'Create Zone'}</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleSubmit} className="space-y-4 mt-2">
            <div className="space-y-2">
              <Label>Zone Name *</Label>
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="e.g., Executive Parking, Ground Floor Access" required data-testid="zone-name-input" />
            </div>

            <div className="space-y-2">
              <Label>Building *</Label>
              <Select value={form.building_id} onValueChange={(val) => setForm({ ...form, building_id: val })}>
                <SelectTrigger data-testid="zone-building-select">
                  <SelectValue placeholder="Select building" />
                </SelectTrigger>
                <SelectContent>
                  {buildings.map((b) => (
                    <SelectItem key={b.id} value={b.id}>{b.name}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label>Device ID (Optional)</Label>
              <Input value={form.device_id} onChange={(e) => setForm({ ...form, device_id: e.target.value })}
                placeholder="e.g., BARRIER-001" data-testid="zone-device-input" />
            </div>

            {/* Multi-User Selector */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label>Assign Users ({form.assigned_users.length} selected)</Label>
                <Button type="button" variant="ghost" size="sm" className="text-xs text-[#1a2b4a] h-7"
                  onClick={selectAllFiltered} data-testid="select-all-users-btn">
                  {filteredUsers.every(u => form.assigned_users.includes(u.id)) ? 'Deselect All' : 'Select All'}
                </Button>
              </div>

              {/* Search */}
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
                <Input placeholder="Search users..." value={userSearch}
                  onChange={(e) => setUserSearch(e.target.value)} className="pl-9" data-testid="zone-user-search" />
              </div>

              {/* Selected tags */}
              {form.assigned_users.length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {form.assigned_users.map(uid => {
                    const u = users.find(u => u.id === uid);
                    return u ? (
                      <Badge key={uid} className="bg-[#1a2b4a] text-white text-xs cursor-pointer hover:bg-red-600 transition-colors"
                        onClick={() => toggleUser(uid)} data-testid={`selected-user-${uid}`}>
                        {u.first_name} {u.last_name}
                        <X className="w-3 h-3 ml-1" />
                      </Badge>
                    ) : null;
                  })}
                </div>
              )}

              {/* User list */}
              <div className="border rounded-lg max-h-48 overflow-y-auto divide-y" data-testid="user-checklist">
                {filteredUsers.length === 0 ? (
                  <p className="p-3 text-sm text-gray-400 text-center">No users found</p>
                ) : (
                  filteredUsers.map(user => (
                    <label key={user.id}
                      className={`flex items-center gap-3 p-2.5 cursor-pointer hover:bg-gray-50 transition-colors ${
                        form.assigned_users.includes(user.id) ? 'bg-blue-50/50' : ''
                      }`} data-testid={`user-checkbox-${user.id}`}>
                      <Checkbox
                        checked={form.assigned_users.includes(user.id)}
                        onCheckedChange={() => toggleUser(user.id)}
                      />
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium truncate">{user.first_name} {user.last_name}</p>
                        <p className="text-xs text-gray-500 truncate">{user.email}</p>
                      </div>
                      {user.company && (
                        <span className="text-xs text-gray-400 shrink-0">{user.company}</span>
                      )}
                    </label>
                  ))
                )}
              </div>
            </div>

            <div className="flex gap-3 pt-4">
              <Button type="button" variant="outline" className="flex-1" onClick={() => setDialogOpen(false)}>Cancel</Button>
              <Button type="submit" className="flex-1 bg-[#1a2b4a] hover:bg-[#0f1c33] text-white" disabled={submitting}
                data-testid="save-zone-btn">
                {submitting ? 'Saving...' : (editingZone ? 'Update Zone' : 'Create Zone')}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default ZoneManagement;
