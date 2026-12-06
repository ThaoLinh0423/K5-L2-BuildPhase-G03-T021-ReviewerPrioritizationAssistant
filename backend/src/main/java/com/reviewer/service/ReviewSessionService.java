package com.reviewer.service;
import com.reviewer.dto.request.*;
import com.reviewer.dto.response.SessionResponse;
import com.reviewer.entity.*;
import com.reviewer.enums.*;
import com.reviewer.exception.ApiException;
import com.reviewer.mapper.SessionMapper;
import com.reviewer.repository.*;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.data.domain.*;
import java.util.*;
@Service @RequiredArgsConstructor @Transactional(readOnly=true)
public class ReviewSessionService {
 private final ReviewSessionRepository sessions;private final ReviewLogRepository logs;private final DatasetService dataset;private final SessionMapper mapper;
 public ReviewSession get(long id){return sessions.findById(id).orElseThrow(()->ApiException.missing("Session not found"));}
 public ReviewSession active(long id){var s=get(id);if(s.getStatus()!=SessionStatus.ACTIVE)throw ApiException.bad("Session completed");checkVersion(s);return s;}
 public void checkVersion(ReviewSession s){if(!dataset.version().equals(s.getDatasetVersion()))throw ApiException.bad("Dataset version changed; create a new session");}
 private boolean blind(ReviewMode m,boolean b,String purpose){if("AUDIT".equals(purpose)&&m!=ReviewMode.SEQUENTIAL)throw ApiException.bad("Audit requires sequential mode");return b||m==ReviewMode.SEQUENTIAL||"AUDIT".equals(purpose);}
 @Transactional public SessionResponse create(SessionRequest r){String purpose=r.purpose()==null?"DEMO":r.purpose();if(!Set.of("DEMO","PILOT","AUDIT").contains(purpose))throw ApiException.bad("Invalid purpose");var s=sessions.save(new ReviewSession(r.reviewerCode().strip(),r.mode(),r.budgetPercent(),blind(r.mode(),r.blind(),purpose),dataset.version(),purpose));log(s,null,"START_SESSION",null,0);return mapper.map(s);}
 public SessionResponse detail(long id){return mapper.map(get(id));}
 public Map<String,Object> list(int page,int size){if(page<0||size<1||size>100)throw ApiException.bad("Invalid pagination");var p=sessions.findAll(PageRequest.of(page,size,Sort.by(Sort.Direction.DESC,"id")));return Map.of("content",p.getContent().stream().map(mapper::map).toList(),"page",page,"size",size,"total_elements",p.getTotalElements(),"total_pages",p.getTotalPages());}
 @Transactional public SessionResponse complete(long id){var s=get(id);if(s.getStatus()==SessionStatus.ACTIVE){s.complete();log(s,null,"END_SESSION",null,0);}return mapper.map(s);}
 @Transactional public SessionResponse settings(long id,SettingsRequest r){var s=active(id);if(!"DEMO".equals(s.getPurpose()))throw ApiException.bad("Pilot and audit settings are locked");s.configure(r.mode(),r.budgetPercent(),blind(r.mode(),r.blind(),s.getPurpose()));log(s,null,"CHANGE_SETTINGS",dataset.json(r),0);return mapper.map(s);}
 public void log(ReviewSession s,String image,String action,String data,long duration){logs.save(new ReviewLog(s,image,action,data,duration));}
}
