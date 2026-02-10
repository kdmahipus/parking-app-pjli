import React, { useState, useEffect } from 'react';
import { buildingsAPI, slotsAPI } from '../../services/api';
import { Button } from '../../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../../components/ui/card';
import { Input } from '../../components/ui/input';
import { Label } from '../../components/ui/label';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../components/ui/tabs';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '../../components/ui/dialog';
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from '../../components/ui/accordion';
import { Badge } from '../../components/ui/badge';
import { toast } from 'sonner';
import { 
  Plus, Building2, MapPin, Layers, Trash2, Edit, Check, X, Pencil, Grid3x3
} from 'lucide-react';

const BuildingManagement = () => {
  const [buildings, setBuildings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [addFloorDialogOpen, setAddFloorDialogOpen] = useState(false);
  const [addSlotsDialogOpen, setAddSlotsDialogOpen] = useState(false);
  const [selectedBuildingId, setSelectedBuildingId] = useState(null);
  const [selectedFloorId, setSelectedFloorId] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [editingSlotId, setEditingSlotId] = useState(null);
  const [editSlotLabel, setEditSlotLabel] = useState('');

  const [newBuilding, setNewBuilding] = useState({
    name: '', address: '', total_floors: 1, slots_per_floor: 10, slot_prefix: ''
  });
  const [newFloor, setNewFloor] = useState({
    label: '', slot_count: 10, slot_prefix: '', slot_labels_raw: '', mode: 'prefix'
  });
  const [bulkSlots, setBulkSlots] = useState({
    slot_count: 5, slot_prefix: '', slot_labels_raw: '', mode: 'prefix'
  });

  useEffect(() => { fetchBuildings(); }, []);

  const fetchBuildings = async () => {
    try {
      const response = await buildingsAPI.getAll();
      setBuildings(response.data);
    } catch (error) {
      toast.error('Failed to load buildings');
    } finally {
      setLoading(false);
    }
  };

  // Preview slot labels based on inputs
  const getPreviewLabels = (prefix, count, start = 1) => {
    const labels = [];
    for (let i = 0; i < Math.min(count, 20); i++) {
      labels.push(`${prefix}${start + i}`);
    }
    if (count > 20) labels.push(`...+${count - 20} more`);
    return labels;
  };

  const parseCustomLabels = (raw) => {
    return raw.split(/[,\n]/).map(s => s.trim()).filter(Boolean);
  };

  const handleCreateBuilding = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await buildingsAPI.create({
        name: newBuilding.name,
        address: newBuilding.address,
        total_floors: newBuilding.total_floors,
        slots_per_floor: newBuilding.slots_per_floor,
        slot_prefix: newBuilding.slot_prefix || null
      });
      toast.success('Building created successfully');
      setDialogOpen(false);
      setNewBuilding({ name: '', address: '', total_floors: 1, slots_per_floor: 10, slot_prefix: '' });
      fetchBuildings();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to create building');
    } finally {
      setSubmitting(false);
    }
  };

  const handleAddFloor = async (e) => {
    e.preventDefault();
    if (!selectedBuildingId) return;
    setSubmitting(true);
    try {
      const payload = {
        label: newFloor.label,
        building_id: selectedBuildingId,
        slot_count: newFloor.mode === 'prefix' ? newFloor.slot_count : 0
      };
      if (newFloor.mode === 'prefix') {
        payload.slot_prefix = newFloor.slot_prefix || null;
        payload.slot_count = newFloor.slot_count;
      } else {
        const labels = parseCustomLabels(newFloor.slot_labels_raw);
        if (labels.length === 0) { toast.error('Enter at least one slot label'); setSubmitting(false); return; }
        payload.slot_labels = labels;
        payload.slot_count = labels.length;
      }
      await buildingsAPI.addFloor(selectedBuildingId, payload);
      toast.success('Floor added successfully');
      setAddFloorDialogOpen(false);
      setNewFloor({ label: '', slot_count: 10, slot_prefix: '', slot_labels_raw: '', mode: 'prefix' });
      fetchBuildings();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to add floor');
    } finally {
      setSubmitting(false);
    }
  };

  const handleAddSlots = async (e) => {
    e.preventDefault();
    if (!selectedFloorId) return;
    setSubmitting(true);
    try {
      const payload = {};
      if (bulkSlots.mode === 'prefix') {
        payload.slot_count = bulkSlots.slot_count;
        payload.slot_prefix = bulkSlots.slot_prefix || null;
      } else {
        const labels = parseCustomLabels(bulkSlots.slot_labels_raw);
        if (labels.length === 0) { toast.error('Enter at least one slot label'); setSubmitting(false); return; }
        payload.slot_labels = labels;
      }
      const res = await slotsAPI.addToFloor(selectedFloorId, payload);
      toast.success(res.data.message);
      setAddSlotsDialogOpen(false);
      setBulkSlots({ slot_count: 5, slot_prefix: '', slot_labels_raw: '', mode: 'prefix' });
      fetchBuildings();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to add slots');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRenameSlot = async (slotId) => {
    if (!editSlotLabel.trim()) { toast.error('Label cannot be empty'); return; }
    try {
      await slotsAPI.rename(slotId, editSlotLabel.trim());
      toast.success('Slot renamed');
      setEditingSlotId(null);
      fetchBuildings();
    } catch (error) {
      toast.error('Failed to rename slot');
    }
  };

  const handleDeleteSlot = async (slotId) => {
    if (!window.confirm('Delete this slot?')) return;
    try {
      await slotsAPI.delete(slotId);
      toast.success('Slot deleted');
      fetchBuildings();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to delete slot');
    }
  };

  const handleDeleteBuilding = async (buildingId) => {
    if (!window.confirm('Delete this building and all its floors/slots?')) return;
    try {
      await buildingsAPI.delete(buildingId);
      toast.success('Building deleted');
      fetchBuildings();
    } catch (error) {
      toast.error('Failed to delete building');
    }
  };

  const startEditSlot = (slot) => {
    setEditingSlotId(slot.id);
    setEditSlotLabel(slot.label);
  };

  const getSlotStatusCounts = (floor) => {
    const available = floor.slots?.filter(s => s.status === 'available').length || 0;
    const total = floor.slots?.length || 0;
    return { available, total };
  };

  // Slot naming mode UI (reusable for floors and bulk add)
  const SlotNamingUI = ({ data, setData, existingCount = 0 }) => (
    <div className="space-y-4 border rounded-lg p-4 bg-gray-50">
      <Label className="text-sm font-semibold text-gray-700">Slot Naming</Label>
      <Tabs value={data.mode} onValueChange={(val) => setData({ ...data, mode: val })}>
        <TabsList className="grid w-full grid-cols-2">
          <TabsTrigger value="prefix" data-testid="mode-prefix">Prefix + Number</TabsTrigger>
          <TabsTrigger value="custom" data-testid="mode-custom">Custom Labels</TabsTrigger>
        </TabsList>

        <TabsContent value="prefix" className="space-y-3 mt-3">
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1">
              <Label className="text-xs text-gray-500">Prefix</Label>
              <Input
                value={data.slot_prefix}
                onChange={(e) => setData({ ...data, slot_prefix: e.target.value })}
                placeholder="e.g. A-, B1-, P-"
                data-testid="slot-prefix-input"
              />
            </div>
            <div className="space-y-1">
              <Label className="text-xs text-gray-500">Number of Slots</Label>
              <Input
                type="number" min="1" max="200"
                value={data.slot_count}
                onChange={(e) => setData({ ...data, slot_count: parseInt(e.target.value) || 1 })}
                data-testid="slot-count-input"
              />
            </div>
          </div>
          {/* Preview */}
          {data.slot_prefix && data.slot_count > 0 && (
            <div className="space-y-1">
              <Label className="text-xs text-gray-500">Preview</Label>
              <div className="flex flex-wrap gap-1.5">
                {getPreviewLabels(data.slot_prefix, data.slot_count, existingCount + 1).map((l, i) => (
                  <span key={i} className="px-2 py-0.5 bg-white border rounded text-xs font-mono text-[#1a2b4a]">{l}</span>
                ))}
              </div>
            </div>
          )}
        </TabsContent>

        <TabsContent value="custom" className="space-y-3 mt-3">
          <div className="space-y-1">
            <Label className="text-xs text-gray-500">Enter slot labels (comma or newline separated)</Label>
            <textarea
              className="w-full border rounded-md p-2 text-sm font-mono min-h-[80px] focus:outline-none focus:ring-2 focus:ring-[#1a2b4a]"
              value={data.slot_labels_raw}
              onChange={(e) => setData({ ...data, slot_labels_raw: e.target.value })}
              placeholder={"VIP-01, VIP-02, VIP-03\nEV-01, EV-02\nA1, A2, B1, B2"}
              data-testid="custom-labels-input"
            />
          </div>
          {/* Preview */}
          {data.slot_labels_raw && (
            <div className="space-y-1">
              <Label className="text-xs text-gray-500">Preview ({parseCustomLabels(data.slot_labels_raw).length} slots)</Label>
              <div className="flex flex-wrap gap-1.5">
                {parseCustomLabels(data.slot_labels_raw).map((l, i) => (
                  <span key={i} className="px-2 py-0.5 bg-white border rounded text-xs font-mono text-[#1a2b4a]">{l}</span>
                ))}
              </div>
            </div>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-[#1a2b4a]"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="building-management-page">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-800">Building Management</h1>
          <p className="text-gray-500">{buildings.length} buildings configured</p>
        </div>
        <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
          <DialogTrigger asChild>
            <Button className="bg-[#1a2b4a] hover:bg-[#0f1c33] text-white" data-testid="add-building-btn">
              <Plus className="w-4 h-4 mr-2" /> Add Building
            </Button>
          </DialogTrigger>
          <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
            <DialogHeader>
              <DialogTitle>Add New Building</DialogTitle>
            </DialogHeader>
            <form onSubmit={handleCreateBuilding} className="space-y-4 mt-4">
              <div className="space-y-2">
                <Label>Building Name *</Label>
                <Input value={newBuilding.name} onChange={(e) => setNewBuilding({ ...newBuilding, name: e.target.value })} placeholder="e.g., Cebuana Tower A" required data-testid="building-name-input" />
              </div>
              <div className="space-y-2">
                <Label>Address *</Label>
                <Input value={newBuilding.address} onChange={(e) => setNewBuilding({ ...newBuilding, address: e.target.value })} placeholder="e.g., 123 Ayala Avenue, Makati" required data-testid="building-address-input" />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label>Number of Floors</Label>
                  <Input type="number" min="1" max="50" value={newBuilding.total_floors} onChange={(e) => setNewBuilding({ ...newBuilding, total_floors: parseInt(e.target.value) || 1 })} data-testid="building-floors-input" />
                </div>
                <div className="space-y-2">
                  <Label>Slots per Floor</Label>
                  <Input type="number" min="1" max="200" value={newBuilding.slots_per_floor} onChange={(e) => setNewBuilding({ ...newBuilding, slots_per_floor: parseInt(e.target.value) || 10 })} data-testid="building-slots-input" />
                </div>
              </div>
              <div className="space-y-2">
                <Label>Slot Label Prefix</Label>
                <Input value={newBuilding.slot_prefix} onChange={(e) => setNewBuilding({ ...newBuilding, slot_prefix: e.target.value })} placeholder="e.g. A-, P1-, leave empty for auto" data-testid="building-slot-prefix-input" />
                <p className="text-xs text-gray-400">Slots will be named: {newBuilding.slot_prefix || 'F1-'}1, {newBuilding.slot_prefix || 'F1-'}2, ...</p>
              </div>
              {/* Preview */}
              {newBuilding.slots_per_floor > 0 && (
                <div className="space-y-1">
                  <Label className="text-xs text-gray-500">Preview (Floor 1)</Label>
                  <div className="flex flex-wrap gap-1.5">
                    {getPreviewLabels(newBuilding.slot_prefix || 'F1-', newBuilding.slots_per_floor).map((l, i) => (
                      <span key={i} className="px-2 py-0.5 bg-gray-50 border rounded text-xs font-mono text-[#1a2b4a]">{l}</span>
                    ))}
                  </div>
                </div>
              )}
              <div className="flex gap-3 pt-4">
                <Button type="button" variant="outline" className="flex-1" onClick={() => setDialogOpen(false)}>Cancel</Button>
                <Button type="submit" className="flex-1 bg-[#1a2b4a] hover:bg-[#0f1c33] text-white" disabled={submitting} data-testid="save-building-btn">
                  {submitting ? 'Creating...' : 'Create Building'}
                </Button>
              </div>
            </form>
          </DialogContent>
        </Dialog>
      </div>

      {/* Add Floor Dialog */}
      <Dialog open={addFloorDialogOpen} onOpenChange={setAddFloorDialogOpen}>
        <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Add New Floor</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleAddFloor} className="space-y-4 mt-4">
            <div className="space-y-2">
              <Label>Floor Label *</Label>
              <Input value={newFloor.label} onChange={(e) => setNewFloor({ ...newFloor, label: e.target.value })} placeholder="e.g., Basement 2, Level 3" required data-testid="floor-label-input" />
            </div>
            <SlotNamingUI data={newFloor} setData={setNewFloor} />
            <div className="flex gap-3 pt-4">
              <Button type="button" variant="outline" className="flex-1" onClick={() => setAddFloorDialogOpen(false)}>Cancel</Button>
              <Button type="submit" className="flex-1 bg-[#1a2b4a] hover:bg-[#0f1c33] text-white" disabled={submitting} data-testid="save-floor-btn">
                {submitting ? 'Adding...' : 'Add Floor'}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Add Slots Dialog */}
      <Dialog open={addSlotsDialogOpen} onOpenChange={setAddSlotsDialogOpen}>
        <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Add Slots to Floor</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleAddSlots} className="space-y-4 mt-4">
            <SlotNamingUI data={bulkSlots} setData={setBulkSlots} />
            <div className="flex gap-3 pt-4">
              <Button type="button" variant="outline" className="flex-1" onClick={() => setAddSlotsDialogOpen(false)}>Cancel</Button>
              <Button type="submit" className="flex-1 bg-[#1a2b4a] hover:bg-[#0f1c33] text-white" disabled={submitting} data-testid="save-bulk-slots-btn">
                {submitting ? 'Adding...' : 'Add Slots'}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Buildings List */}
      {buildings.length === 0 ? (
        <Card className="border-dashed border-2 border-gray-200">
          <CardContent className="p-12 text-center">
            <Building2 className="w-16 h-16 mx-auto text-gray-300 mb-4" />
            <h3 className="text-lg font-semibold text-gray-600 mb-2">No Buildings Configured</h3>
            <p className="text-gray-500 mb-4">Add your first building to start managing parking</p>
            <Button className="bg-[#1a2b4a] hover:bg-[#0f1c33] text-white" onClick={() => setDialogOpen(true)}>
              <Plus className="w-4 h-4 mr-2" /> Add Building
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-6">
          {buildings.map((building) => (
            <Card key={building.id} className="overflow-hidden" data-testid={`building-card-${building.id}`}>
              <CardHeader className="bg-gradient-to-r from-[#1a2b4a] to-[#0f1c33] text-white">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-12 h-12 bg-white/20 rounded-lg flex items-center justify-center">
                      <Building2 className="w-7 h-7" />
                    </div>
                    <div>
                      <CardTitle className="text-xl">{building.name}</CardTitle>
                      <p className="text-white/70 text-sm flex items-center gap-1 mt-1">
                        <MapPin className="w-4 h-4" /> {building.address}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button variant="ghost" size="sm" className="text-white/70 hover:text-white hover:bg-white/20"
                      onClick={() => { setSelectedBuildingId(building.id); setAddFloorDialogOpen(true); }}
                      data-testid={`add-floor-btn-${building.id}`}>
                      <Plus className="w-4 h-4 mr-1" /> Add Floor
                    </Button>
                    <Button variant="ghost" size="sm" className="text-white/70 hover:text-white hover:bg-red-500/20"
                      onClick={() => handleDeleteBuilding(building.id)}
                      data-testid={`delete-building-btn-${building.id}`}>
                      <Trash2 className="w-4 h-4" />
                    </Button>
                  </div>
                </div>
              </CardHeader>

              <CardContent className="p-0">
                {building.floors?.length > 0 ? (
                  <Accordion type="single" collapsible>
                    {building.floors.map((floor) => {
                      const { available, total } = getSlotStatusCounts(floor);
                      return (
                        <AccordionItem key={floor.id} value={floor.id}>
                          <AccordionTrigger className="px-4 hover:no-underline">
                            <div className="flex items-center justify-between w-full pr-4">
                              <div className="flex items-center gap-3">
                                <div className="w-8 h-8 bg-[#1a2b4a]/10 rounded-lg flex items-center justify-center">
                                  <Layers className="w-4 h-4 text-[#1a2b4a]" />
                                </div>
                                <span className="font-medium">{floor.label}</span>
                              </div>
                              <div className="flex items-center gap-2">
                                <Badge variant="outline" className="bg-green-50 text-green-700">{available} available</Badge>
                                <Badge variant="outline">{total} total</Badge>
                              </div>
                            </div>
                          </AccordionTrigger>
                          <AccordionContent>
                            <div className="px-4 pb-4">
                              <div className="bg-gray-50 rounded-lg p-4">
                                <div className="grid grid-cols-5 md:grid-cols-10 gap-2">
                                  {floor.slots?.map((slot) => (
                                    <div key={slot.id} className="group relative">
                                      {editingSlotId === slot.id ? (
                                        <div className="flex flex-col gap-1">
                                          <Input
                                            value={editSlotLabel}
                                            onChange={(e) => setEditSlotLabel(e.target.value.toUpperCase())}
                                            className="h-8 text-xs font-mono text-center uppercase px-1"
                                            autoFocus
                                            onKeyDown={(e) => {
                                              if (e.key === 'Enter') handleRenameSlot(slot.id);
                                              if (e.key === 'Escape') setEditingSlotId(null);
                                            }}
                                            data-testid={`edit-slot-input-${slot.id}`}
                                          />
                                          <div className="flex gap-1">
                                            <Button size="sm" variant="ghost" className="h-6 w-6 p-0 text-green-600"
                                              onClick={() => handleRenameSlot(slot.id)}>
                                              <Check className="w-3 h-3" />
                                            </Button>
                                            <Button size="sm" variant="ghost" className="h-6 w-6 p-0 text-gray-400"
                                              onClick={() => setEditingSlotId(null)}>
                                              <X className="w-3 h-3" />
                                            </Button>
                                          </div>
                                        </div>
                                      ) : (
                                        <div
                                          className={`aspect-square rounded-lg flex items-center justify-center text-xs font-mono cursor-pointer transition-all
                                            ${slot.status === 'available'
                                              ? 'bg-green-100 border-2 border-green-300 text-green-700 hover:border-[#1a2b4a] hover:ring-1 hover:ring-[#1a2b4a]'
                                              : 'bg-gray-200 border-2 border-gray-300 text-gray-500'}`}
                                          title={`Slot ${slot.label} - Click to rename`}
                                          onClick={() => startEditSlot(slot)}
                                          data-testid={`slot-${slot.id}`}
                                        >
                                          {slot.label}
                                          <Pencil className="w-2.5 h-2.5 absolute top-0.5 right-0.5 opacity-0 group-hover:opacity-60 text-[#1a2b4a]" />
                                        </div>
                                      )}
                                    </div>
                                  ))}
                                </div>
                                {/* Floor actions */}
                                <div className="flex items-center justify-between mt-4 pt-3 border-t border-gray-200">
                                  <div className="flex items-center gap-4 text-xs text-gray-500">
                                    <div className="flex items-center gap-1">
                                      <div className="w-3 h-3 bg-green-100 border border-green-300 rounded"></div>
                                      <span>Available</span>
                                    </div>
                                    <div className="flex items-center gap-1">
                                      <div className="w-3 h-3 bg-gray-200 border border-gray-300 rounded"></div>
                                      <span>Reserved</span>
                                    </div>
                                    <span className="text-gray-400">Click any slot to rename</span>
                                  </div>
                                  <Button variant="outline" size="sm"
                                    className="text-[#1a2b4a] border-[#1a2b4a]/30 hover:bg-[#1a2b4a]/5"
                                    onClick={() => { setSelectedFloorId(floor.id); setAddSlotsDialogOpen(true); }}
                                    data-testid={`add-slots-btn-${floor.id}`}>
                                    <Grid3x3 className="w-3 h-3 mr-1" /> Add Slots
                                  </Button>
                                </div>
                              </div>
                            </div>
                          </AccordionContent>
                        </AccordionItem>
                      );
                    })}
                  </Accordion>
                ) : (
                  <div className="p-8 text-center text-gray-500">
                    <Layers className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                    <p>No floors configured</p>
                    <Button variant="outline" size="sm" className="mt-2"
                      onClick={() => { setSelectedBuildingId(building.id); setAddFloorDialogOpen(true); }}>
                      Add First Floor
                    </Button>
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

export default BuildingManagement;
