# In order to run manage.py 
export PYTHONPATH=$PYTHONPATH:/home/ubuntu/lasair-lsst/webserver/lasair
export PYTHONPATH=$PYTHONPATH:/home/ubuntu/lasair-lsst/common

# To build the static files (npm ci, gulp build, collectstatic):
~/lasair-lsst/webserver/build_static.sh
