   import http from 'k6/http';                                                                                                                                                   
    import { check, group, sleep } from 'k6';                                                                                                                                     
                                                                                                                                                                                  
    const BASE_URL = 'http://localhost:8000/api/v1';                                                                                                                              
                                                                                                                                                                                  
    // Society ID from our seeder                                                                                                                                                 
    const TARGET_SOCIETY_ID = '13598c44-7a45-4088-822a-1e5e18f91679';                                                                                                             
                                                                                                                                                                                  
    // Setup phase: runs ONCE before traffic starts to authenticate and obtain the JWT                                                                                            
    export function setup() {                                                                                                                                                     
      const loginPayload = JSON.stringify({                                                                                                                                       
        email: 'perf_user_1@society.com',                                                                                                                                         
        password: 'Password@123',                                                                                                                                                 
      });                                                                                                                                                                         
                                                                                                                                                                                  
      const res = http.post(`${BASE_URL}/auth/login`, loginPayload, {                                                                                                             
        headers: { 'Content-Type': 'application/json' },                                                                                                                          
      });                                                                                                                                                                         
                                                                                                                                                                                  
      const checkRes = check(res, {                                                                                                                                               
        'setup login successful (200)': (r) => r.status === 200,                                                                                                                  
      });                                                                                                                                                                         
                                                                                                                                                                                  
      if (!checkRes) {                                                                                                                                                            
        console.error(`Setup login failed with status ${res.status}: ${res.body}`);                                                                                               
        return { token: null, societyId: TARGET_SOCIETY_ID };                                                                                                                     
      }                                                                                                                                                                           
                                                                                                                                                                                  
      const jsonBody = res.json();                                                                                                                                                
      const token = jsonBody.data && jsonBody.data.access_token ? jsonBody.data.access_token : null;                                                                              
                                                                                                                                                                                  
      return { token: token, societyId: TARGET_SOCIETY_ID };                                                                                                                      
    }                                                                                                                                                                             
                                                                                                                                                                                  
    export default function (data) {                                                                                                                                              
      if (!data.token) {                                                                                                                                                          
        return;                                                                                                                                                                   
      }                                                                                                                                                                           
                                                                                                                                                                                  
      const authParams = {                                                                                                                                                        
        headers: {                                                                                                                                                                
          'Content-Type': 'application/json',                                                                                                                                     
          'Authorization': `Bearer ${data.token}`,                                                                                                                                
        },                                                                                                                                                                        
      };                                                                                                                                                                          
                                                                                                                                                                                  
      // Roll a dice (1-100) to distribute traffic realistically                                                                                                                  
      const rand = Math.floor(Math.random() * 100) + 1;                                                                                                                           
                                                                                                                                                                                  
      if (rand <= 60) {                                                                                                                                                           
        // -------------------------------------------------------------                                                                                                          
        // Scenario 1 (60%): Read Notices (I/O Read)                                                                                                                              
        // -------------------------------------------------------------                                                                                                          
        group('Read Notices', function () {                                                                                                                                       
          const res = http.get(`${BASE_URL}/societies/${data.societyId}/notices`, authParams);                                                                                    
          check(res, {                                                                                                                                                            
            'notices fetched (200)': (r) => r.status === 200,                                                                                                                     
          });                                                                                                                                                                     
        });                                                                                                                                                                       
      } else if (rand <= 90) {                                                                                                                                                    
        // -------------------------------------------------------------                                                                                                          
        // Scenario 2 (30%): Create Visitor Pass (Transactional Write)                                                                                                            
        // -------------------------------------------------------------                                                                                                          
        group('Create Visitor Pass', function () {                                                                                                                                
          const visitorPayload = JSON.stringify({                                                                                                                                 
            visitor_name: 'Guest Delivery',                                                                                                                                       
            visitor_phone: '+919876543210',                                                                                                                                       
            visitor_type: 'guest',                                                                                                                                                
            valid_hours: 12,                                                                                                                                                      
            vehicle_number: 'MH-12-AB-9999',                                                                                                                                      
          });                                                                                                                                                                     
                                                                                                                                                                                  
          const res = http.post(                                                                                                                                                  
            `${BASE_URL}/societies/${data.societyId}/visitor-passes`,                                                                                                             
            visitorPayload,                                                                                                                                                       
            authParams                                                                                                                                                            
          );                                                                                                                                                                      
                                                                                                                                                                                  
          check(res, {                                                                                                                                                            
            'visitor pass created (201)': (r) => r.status === 201,                                                                                                                
          });                                                                                                                                                                     
        });                                                                                                                                                                       
      } else {                                                                                                                                                                    
        // -------------------------------------------------------------                                                                                                          
        // Scenario 3 (10%): Resident Login (CPU-bound Bcrypt)                                                                                                                    
        // -------------------------------------------------------------                                                                                                          
        group('User Login', function () {                                                                                                                                         
          const loginPayload = JSON.stringify({                                                                                                                                   
            email: 'perf_user_1@society.com',                                                                                                                                     
            password: 'Password@123',                                                                                                                                             
          });                                                                                                                                                                     
                                                                                                                                                                                  
          const res = http.post(`${BASE_URL}/auth/login`, loginPayload, {                                                                                                         
            headers: { 'Content-Type': 'application/json' },                                                                                                                      
          });                                                                                                                                                                     
                                                                                                                                                                                  
          check(res, {                                                                                                                                                            
            'login successful (200)': (r) => r.status === 200,                                                                                                                    
          });                                                                                                                                                                     
        });                                                                                                                                                                       
      }                                                                                                                                                                           
                                                                                                                                                                                  
      // Pacing: simulate realistic user pause between actions (100ms - 300ms)                                                                                                    
      sleep(0.2);                                                                                                                                                                 
    }          