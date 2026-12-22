import numpy as np,glob
for f in sorted(glob.glob('mesh*.npz')):
 z=np.load(f);q=z['q'];o=z['old']
 print(f, 'w ratio, L R, roll, yaw, nose',np.nanpercentile(np.c_[q[:,2]/o[:,2],(q[:,0]-q[:,4])/o[:,2],(q[:,6]-q[:,0])/o[:,2],np.arctan2(q[:,7]-q[:,5],q[:,6]-q[:,4]),q[:,3],(q[:,1]-q[:,9])/o[:,2]],[1,50,99],axis=0).round(2))
