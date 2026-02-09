import React, { useState, useEffect } from 'react';
import { buildingsAPI } from '../../services/api';
import { Button } from '../../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../../components/ui/card';
import { Input } from '../../components/ui/input';
import { Label } from '../../components/ui/label';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '../../components/ui/dialog';
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from '../../components/ui/accordion';
import { toast } from 'sonner';
import { 
  Plus, Building2, MapPin, Layers, Car, Trash2, Edit
} from 'lucide-react';
import { Badge } from '../../components/ui/badge';

const BuildingManagement = () => {
  const [buildings, setBuildings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [addFloorDialogOpen, setAddFloorDialogOpen] = useState(false);
  const [selectedBuildingId, setSelectedBuildingId] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const [newBuilding, setNewBuilding] = useState({
    name: '',
    address: '',
    total_floors: 1,
    slots_per_floor: 10
  });

  const [newFloor, setNewFloor] = useState({
    label: '',
    slot_count: 10
  });

  useEffect(() => {
    fetchBuildings();
  }, []);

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

  const handleCreateBuilding = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await buildingsAPI.create(newBuilding);
      toast.success('Building created successfully');
      setDialogOpen(false);
      setNewBuilding({ name: '', address: '', total_floors: 1, slots_per_floor: 10 });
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
      await buildingsAPI.addFloor(selectedBuildingId, {
        ...newFloor,
        building_id: selectedBuildingId
      });
      toast.success('Floor added successfully');
      setAddFloorDialogOpen(false);
      setNewFloor({ label: '', slot_count: 10 });
      fetchBuildings();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to add floor');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteBuilding = async (buildingId) => {
    if (!window.confirm('Are you sure? This will delete all floors and slots in this building.')) return;
    
    try {
      await buildingsAPI.delete(buildingId);
      toast.success('Building deleted');
      fetchBuildings();
    } catch (error) {
      toast.error('Failed to delete building');
    }
  };

  const openAddFloorDialog = (buildingId) => {
    setSelectedBuildingId(buildingId);
    setAddFloorDialogOpen(true);
  };

  const getSlotStatusCounts = (floor) => {
    const available = floor.slots?.filter(s => s.status === 'available').length || 0;
    const total = floor.slots?.length || 0;
    return { available, total };
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-[#1a2b4a]"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="building-management-page">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-800">Building Management</h1>
          <p className="text-gray-500">{buildings.length} buildings configured</p>
        </div>
        
        <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
          <DialogTrigger asChild>
            <Button className="bg-[#1a2b4a] hover:bg-[#0f1c33] text-white" data-testid="add-building-btn">
              <Plus className="w-4 h-4 mr-2" />
              Add Building
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Add New Building</DialogTitle>
            </DialogHeader>
            <form onSubmit={handleCreateBuilding} className="space-y-4 mt-4">
              <div className="space-y-2">
                <Label>Building Name *</Label>
                <Input
                  value={newBuilding.name}
                  onChange={(e) => setNewBuilding({ ...newBuilding, name: e.target.value })}
                  placeholder="e.g., Cebuana Tower A"
                  required
                  data-testid="building-name-input"
                />
              </div>
              
              <div className="space-y-2">
                <Label>Address *</Label>
                <Input
                  value={newBuilding.address}
                  onChange={(e) => setNewBuilding({ ...newBuilding, address: e.target.value })}
                  placeholder="e.g., 123 Ayala Avenue, Makati"
                  required
                  data-testid="building-address-input"
                />
              </div>
              
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label>Number of Floors</Label>
                  <Input
                    type="number"
                    min="1"
                    max="50"
                    value={newBuilding.total_floors}
                    onChange={(e) => setNewBuilding({ ...newBuilding, total_floors: parseInt(e.target.value) || 1 })}
                    data-testid="building-floors-input"
                  />
                </div>
                <div className="space-y-2">
                  <Label>Slots per Floor</Label>
                  <Input
                    type="number"
                    min="1"
                    max="100"
                    value={newBuilding.slots_per_floor}
                    onChange={(e) => setNewBuilding({ ...newBuilding, slots_per_floor: parseInt(e.target.value) || 10 })}
                    data-testid="building-slots-input"
                  />
                </div>
              </div>
              
              <div className="flex gap-3 pt-4">
                <Button type="button" variant="outline" className="flex-1" onClick={() => setDialogOpen(false)}>
                  Cancel
                </Button>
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
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add New Floor</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleAddFloor} className="space-y-4 mt-4">
            <div className="space-y-2">
              <Label>Floor Label *</Label>
              <Input
                value={newFloor.label}
                onChange={(e) => setNewFloor({ ...newFloor, label: e.target.value })}
                placeholder="e.g., Basement 2, Level 3"
                required
                data-testid="floor-label-input"
              />
            </div>
            
            <div className="space-y-2">
              <Label>Number of Slots</Label>
              <Input
                type="number"
                min="1"
                max="100"
                value={newFloor.slot_count}
                onChange={(e) => setNewFloor({ ...newFloor, slot_count: parseInt(e.target.value) || 10 })}
                data-testid="floor-slots-input"
              />
            </div>
            
            <div className="flex gap-3 pt-4">
              <Button type="button" variant="outline" className="flex-1" onClick={() => setAddFloorDialogOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" className="flex-1 bg-[#1a2b4a] hover:bg-[#0f1c33] text-white" disabled={submitting} data-testid="save-floor-btn">
                {submitting ? 'Adding...' : 'Add Floor'}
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
            <Button 
              className="bg-[#1a2b4a] hover:bg-[#0f1c33] text-white"
              onClick={() => setDialogOpen(true)}
            >
              <Plus className="w-4 h-4 mr-2" />
              Add Building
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
                        <MapPin className="w-4 h-4" />
                        {building.address}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-white/70 hover:text-white hover:bg-white/20"
                      onClick={() => openAddFloorDialog(building.id)}
                      data-testid={`add-floor-btn-${building.id}`}
                    >
                      <Plus className="w-4 h-4 mr-1" />
                      Add Floor
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-white/70 hover:text-white hover:bg-red-500/20"
                      onClick={() => handleDeleteBuilding(building.id)}
                      data-testid={`delete-building-btn-${building.id}`}
                    >
                      <Trash2 className="w-4 h-4" />
                    </Button>
                  </div>
                </div>
              </CardHeader>
              
              <CardContent className="p-0">
                {building.floors?.length > 0 ? (
                  <Accordion type="single" collapsible>
                    {building.floors.map((floor, index) => {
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
                                <Badge variant="outline" className="bg-green-50 text-green-700">
                                  {available} available
                                </Badge>
                                <Badge variant="outline">
                                  {total} total
                                </Badge>
                              </div>
                            </div>
                          </AccordionTrigger>
                          <AccordionContent>
                            <div className="px-4 pb-4">
                              <div className="bg-gray-50 rounded-lg p-4">
                                <div className="grid grid-cols-5 md:grid-cols-10 gap-2">
                                  {floor.slots?.map((slot) => (
                                    <div
                                      key={slot.id}
                                      className={`
                                        aspect-square rounded-lg flex items-center justify-center text-xs font-mono
                                        ${slot.status === 'available' 
                                          ? 'bg-green-100 border-2 border-green-300 text-green-700' 
                                          : 'bg-gray-200 border-2 border-gray-300 text-gray-500'}
                                      `}
                                      title={`Slot ${slot.label} - ${slot.status}`}
                                    >
                                      {slot.label}
                                    </div>
                                  ))}
                                </div>
                                <div className="flex items-center gap-4 mt-4 text-xs text-gray-500">
                                  <div className="flex items-center gap-1">
                                    <div className="w-3 h-3 bg-green-100 border border-green-300 rounded"></div>
                                    <span>Available</span>
                                  </div>
                                  <div className="flex items-center gap-1">
                                    <div className="w-3 h-3 bg-gray-200 border border-gray-300 rounded"></div>
                                    <span>Occupied/Reserved</span>
                                  </div>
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
                    <Button 
                      variant="outline" 
                      size="sm" 
                      className="mt-2"
                      onClick={() => openAddFloorDialog(building.id)}
                    >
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
